import os
import sqlite3
import ctypes  # Added import for the browse_files function
from flask import Flask, request, jsonify, render_template, redirect, url_for, flash, send_from_directory, g, current_app, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta, UTC, date
from werkzeug.middleware.proxy_fix import ProxyFix
import jwt
import json
from functools import wraps
from werkzeug.utils import secure_filename
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from wtforms import StringField, PasswordField, SubmitField, BooleanField, SelectField, TextAreaField, HiddenField
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError, Optional, URL
import sys
from pathlib import Path
import uuid
import urllib.parse
import re
import ssl
from data.data_processor import load_and_prepare_data
import time
from data.department_config import get_user_full_name

# Add the parent directory to the Python path so we can import the shared package
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shared.template_renderer import TemplateRenderer
from shared.template_utils import get_template
from shared.chart_config import (
    GOOGLE_CHART_WIDTH, 
    GOOGLE_CHART_HEIGHT,
    MAX_SCALE_FACTOR,
    get_iframe_style_string
)

# Define helper function for url decoding and path resolution
def fix_userprofile_path(file_path):
    """
    Helper function to convert userprofile paths to actual filesystem paths.
    Handles various formats of userprofile paths and fixes URL encoding issues.
    
    This function:
    1. Handles paths with or without leading slashes
    2. Properly decodes URL-encoded characters (including double-encoded ones)
    3. Supports different formats of userprofile references
    4. Returns the absolute filesystem path
    5. Handles direct file paths (C:/...)
    """
    # First check if it's already a direct file path
    if re.match(r'^[a-zA-Z]:[/\\]', file_path):
        return file_path
        
    # Handle URL encoding issues
    try:
        # Handle double encoding (from JavaScript's encodeURIComponent)
        if '%25' in file_path:
            # First decode pass handles %25 -> %
            file_path = urllib.parse.unquote(file_path)
        
        # Regular URL decoding for standard encodings like %20 for spaces
        file_path = urllib.parse.unquote(file_path)
    except Exception as e:
        if app.debug:
            app.logger.error(f"Error decoding URL in fix_userprofile_path: {str(e)}")
    
    # Normalize the path by removing leading slash if present
    if file_path.startswith('/'):
        file_path = file_path[1:]
    
    # Check for userprofile in the path (case insensitive)
    if 'userprofile' in file_path.lower():
        user_home = os.path.expanduser('~')
        
        # Do case-insensitive comparison but keep original case for the path
        file_path_lower = file_path.lower()
        
        # Split the path at userprofile to get the relative path
        if file_path_lower.startswith('userprofile/'):
            # Find the actual index where userprofile/ ends to preserve original case
            idx = len('userprofile/')
            rel_path = file_path[idx:]
        elif '/userprofile/' in file_path_lower:
            # Find the position where /userprofile/ appears
            idx = file_path_lower.find('/userprofile/')
            rel_path = file_path[idx + len('/userprofile/'):]
        else:
            # Handle other possible formats
            # First, locate 'userprofile' in the lowercase version
            idx = file_path_lower.find('userprofile')
            if idx >= 0:
                # Use the same index to get original case version
                rel_path = file_path[idx + len('userprofile'):].lstrip('/')
            else:
                # Fallback - should never happen if we correctly detected 'userprofile'
                rel_path = file_path
        
        # Ensure we have a valid relative path
        rel_path = rel_path.lstrip('/')
            
        # Build the target path
        target_path = os.path.normpath(os.path.join(user_home, rel_path))
        
        return target_path
    
    # If no userprofile in path, return as is
    return file_path

# Initialize Flask app
app = Flask(__name__)
# Configure the application root for this app
app.config['APPLICATION_ROOT'] = '/dashboards' 

app.wsgi_app = ProxyFix(
    app.wsgi_app, 
    x_for=1, 
    x_proto=1, 
    x_host=1, 
    x_prefix=1 # This tells ProxyFix to look for X-Forwarded-Prefix
)

# Initialize CSRF protection
csrf = CSRFProtect(app)

app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-key-for-testing-only')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URI', 'sqlite:///metrology_portal.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['CONTENT_DIR'] = os.environ.get('CONTENT_DIR', os.path.join(app.root_path, 'content'))
app.config['JWT_EXPIRATION_DELTA'] = timedelta(days=1)
app.config['UPLOAD_FOLDER'] = os.environ.get('UPLOAD_FOLDER', os.path.join(app.root_path, 'uploads'))

# Ensure content directory exists
os.makedirs(app.config['CONTENT_DIR'], exist_ok=True)

# Ensure uploads directory exists
uploads_dir = app.config['UPLOAD_FOLDER']
google_sheets_dir = os.path.join(uploads_dir, 'google_sheets_data')
os.makedirs(uploads_dir, exist_ok=True)
os.makedirs(google_sheets_dir, exist_ok=True)
app.logger.info(f"Upload directory set to {uploads_dir}")
app.logger.info(f"Google Sheets data directory set to {google_sheets_dir}")

# Initialize extensions
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Add context processor to provide current datetime to all templates
@app.context_processor
def inject_now():
    return {'now': datetime.now()}

# Registration form
class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    department = SelectField('Department', coerce=str)
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Sign Up')
    
    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('That username is already taken. Please choose a different one.')
    
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('That email is already registered. Please use a different one.')

# Department form for admin
class DepartmentForm(FlaskForm):
    id = StringField('Department ID', validators=[DataRequired(), Length(min=2, max=20)])
    name = StringField('Department Name', validators=[DataRequired(), Length(min=2, max=100)])
    description = TextAreaField('Description')
    apps_script_url = StringField('Google Apps Script URL', validators=[Optional(), URL()])
    submit = SubmitField('Save Department')
    
    def __init__(self, original_id=None, *args, **kwargs):
        super(DepartmentForm, self).__init__(*args, **kwargs)
        self.original_id = original_id
        
    def validate_id(self, id):
        if self.original_id != id.data:
            department = Department.query.filter_by(id=id.data).first()
            if department:
                raise ValidationError('That department ID is already taken. Please choose a different one.')

# User form for admin
class UserForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    department = SelectField('Department', coerce=str)
    password = PasswordField('Password')  # Validators applied conditionally
    confirm_password = PasswordField('Confirm Password')  # Validators applied conditionally
    is_supervisor = BooleanField('Supervisor')
    is_admin = BooleanField('Admin')
    reset_password = BooleanField('Reset Password')
    submit = SubmitField('Save User')
    
    def __init__(self, original_username=None, *args, **kwargs):
        super(UserForm, self).__init__(*args, **kwargs)
        self.original_username = original_username
        
        # Set up validators dynamically based on if this is a new user or editing existing
        if not original_username:  # New user - password required
            self.password.validators = [DataRequired(), Length(min=6)]
            self.confirm_password.validators = [DataRequired(), EqualTo('password')]
        else:  # Existing user - password optional unless reset_password is checked
            self.password.validators = [Length(min=6)]
            self.confirm_password.validators = [EqualTo('password')]
        
    def validate_username(self, username):
        if self.original_username != username.data:
            user = User.query.filter_by(username=username.data).first()
            if user:
                raise ValidationError('That username is already taken. Please choose a different one.')
    
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user and (not self.original_username or user.username != self.original_username):
            raise ValidationError('That email is already registered. Please use a different one.')
    
    def validate_password(self, password):
        # For existing users, only validate if reset_password is checked
        if self.original_username and self.reset_password.data:
            if not password.data:
                raise ValidationError('Password is required when resetting password.')
            if len(password.data) < 6:
                raise ValidationError('Password must be at least 6 characters long.')
        
        # For new users, validation is handled by the validators set in __init__

# Form for creating/editing dashboards
class DashboardCreateForm(FlaskForm):
    department_id = SelectField('Department', validators=[DataRequired()], coerce=str)
    target_user_id = SelectField('Target User', coerce=int, validators=[])
    title = StringField('Dashboard Title', validators=[DataRequired(), Length(min=2, max=200)])
    description = TextAreaField('Description')
    submit = SubmitField('Save Dashboard')
    
    def __init__(self, dashboard_type='department', *args, **kwargs):
        super(DashboardCreateForm, self).__init__(*args, **kwargs)
        # If it's a user dashboard, make target_user_id required
        if dashboard_type == 'user':
            self.target_user_id.validators = [DataRequired()]
        else:
            # For department dashboards, set empty choices to avoid validation error
            self.target_user_id.choices = [(0, 'Not Required')]
        
# Form for the dashboard builder
class DashboardForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired(), Length(min=2, max=200)])
    description = TextAreaField('Description')
    dashboard_json = HiddenField('Dashboard JSON')
    submit = SubmitField('Save Dashboard')

# Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    is_supervisor = db.Column(db.Boolean, default=False)
    is_admin = db.Column(db.Boolean, default=False)
    need_password_reset = db.Column(db.Boolean, default=False)
    department_id = db.Column(db.String(50), db.ForeignKey('department.id'), nullable=True)
    
    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        
    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)
    
    def get_token(self):
        payload = {
            'user_id': self.id,
            'exp': datetime.now(UTC) + app.config['JWT_EXPIRATION_DELTA']
        }
        return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')

class Department(db.Model):
    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    apps_script_url = db.Column(db.String(255), nullable=True)  # URL to the department's Google Apps Script
    users = db.relationship('User', backref='department', lazy=True)
    dashboards = db.relationship('Dashboard', backref='department', lazy=True)

class Dashboard(db.Model):
    """Dashboard model for storing dashboard configurations"""
    id = db.Column(db.Integer, primary_key=True)
    department_id = db.Column(db.String(50), db.ForeignKey('department.id'), nullable=False)
    page_target = db.Column(db.String(20), nullable=False)  # 'department' or 'user'
    target_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    content_path = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    target_user = db.relationship('User', backref=db.backref('dashboards', lazy=True))
    
    def get_content_dir(self):
        """Get the directory where dashboard content is stored"""
        if self.page_target == 'department':
            return os.path.join(app.config['CONTENT_DIR'], str(self.department_id), 'department')
        else:
            # Get the user's username for directory path
            user = User.query.get(self.target_user_id)
            if user:
                # Use username instead of user ID
                return os.path.join(app.config['CONTENT_DIR'], str(self.department_id), 'users', user.username)
            else:
                # Fall back to user ID if user not found (shouldn't happen but safety first)
                app.logger.warning(f"User not found for target_user_id {self.target_user_id}, using ID for path")
                return os.path.join(app.config['CONTENT_DIR'], str(self.department_id), 'users', str(self.target_user_id))
    
    def get_department_dashboard_content(self):
        """
        Retrieves the content of a department dashboard.
        Returns a dictionary containing the dashboard data or None if not found.
        """
        try:
            content_dir = self.get_content_dir()
            json_path = os.path.join(content_dir, 'dashboard.json')
            
            if os.path.exists(json_path):
                with open(json_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            return None
        except Exception as e:
            app.logger.error(f"Error loading department dashboard content: {str(e)}")
            return None
            
    def get_user_dashboard_content(self):
        """
        Retrieves the content of a user dashboard.
        Returns a dictionary containing the dashboard data or None if not found.
        """
        try:
            if self.page_target != 'user':
                app.logger.error("Attempted to get user dashboard content for a non-user dashboard")
                return None
                
            content_dir = self.get_content_dir()
            # Ensure the directory exists
            os.makedirs(content_dir, exist_ok=True)
            
            json_path = os.path.join(content_dir, 'dashboard.json')
            
            if not os.path.exists(json_path):
                # If the dashboard exists but doesn't have content, show placeholder
                return render_template('user_dashboard_placeholder.html', 
                                      department=department,
                                      username=current_user.username)
            
            # Read the dashboard data
            with open(json_path, 'r', encoding='utf-8') as f:
                content = json.load(f)
            
            return content
        except Exception as e:
            app.logger.error(f"Error loading user dashboard content: {str(e)}")
            return None

# Goals System Models
class GoalCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    color = db.Column(db.String(7), default='#007bff')  # Hex color
    is_system_default = db.Column(db.Boolean, default=False)

class Goal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    employee_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    supervisor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('goal_category.id'), nullable=True)
    
    # Goal Details
    due_date = db.Column(db.Date)
    priority = db.Column(db.String(20), default='medium')  # low, medium, high, critical
    status = db.Column(db.String(20), default='active')    # active, completed, paused
    
    # Progress & Approval
    progress_percentage = db.Column(db.Integer, default=0)
    employee_completed = db.Column(db.Boolean, default=False)
    supervisor_approved = db.Column(db.Boolean, default=False)
    completion_date = db.Column(db.DateTime)
    
    # Metadata
    is_recurring = db.Column(db.Boolean, default=False)
    recurring_interval = db.Column(db.String(20))  # weekly, monthly, quarterly, yearly
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    employee = db.relationship('User', foreign_keys=[employee_id], backref='employee_goals')
    supervisor = db.relationship('User', foreign_keys=[supervisor_id], backref='supervised_goals')
    category = db.relationship('GoalCategory', backref='goals')
    comments = db.relationship('GoalComment', backref='goal', cascade='all, delete-orphan')
    milestones = db.relationship('GoalMilestone', backref='goal', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'employee_id': self.employee_id,
            'employee_name': self.employee.username,  # Will be converted to full name in view
            'supervisor_id': self.supervisor_id,
            'supervisor_name': self.supervisor.username,  # Will be converted to full name in view
            'category_id': self.category_id,
            'category': self.category.name if self.category else None,
            'category_color': self.category.color if self.category else '#6c757d',
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'priority': self.priority,
            'status': self.status,
            'progress_percentage': self.progress_percentage,
            'employee_completed': self.employee_completed,
            'supervisor_approved': self.supervisor_approved,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'comments_count': len(self.comments),
            'milestones_count': len(self.milestones),
            'milestones_completed': len([m for m in self.milestones if m.completed])
        }

class GoalComment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey('goal.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    comment = db.Column(db.Text, nullable=False)
    is_private = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='goal_comments')

class GoalMilestone(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey('goal.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    target_date = db.Column(db.Date)
    completed = db.Column(db.Boolean, default=False)
    completed_date = db.Column(db.DateTime)
    order_index = db.Column(db.Integer, default=0)

class GoalTemplate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category_id = db.Column(db.Integer, db.ForeignKey('goal_category.id'))
    default_duration_days = db.Column(db.Integer, default=30)
    milestones_template = db.Column(db.Text)  # JSON string

class GoalView(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey('goal.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    last_viewed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('goal_id', 'user_id', name='_goal_user_view'),)
    
    goal = db.relationship('Goal', backref='views')
    user = db.relationship('User', backref='goal_views')

# Helper functions
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get('Authorization')
        
        if auth_header:
            if auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]
            elif auth_header.startswith('Basic '):
                # Handle basic auth for initial authentication
                return f(*args, **kwargs)
        
        if not token:
            return jsonify({'message': 'Token is missing'}), 401
        
        try:
            payload = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user = User.query.get(payload['user_id'])
            
            if not current_user:
                return jsonify({'message': 'Invalid token'}), 401
                
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Invalid token'}), 401
            
        return f(current_user=current_user, *args, **kwargs)
    
    return decorated

def is_supervisor(user, department_id=None):
    """Check if user is a supervisor for the given department"""
    if not user.is_supervisor:
        return False
    
    if department_id and user.department_id != department_id:
        return False
        
    return True

def is_admin(user):
    """Check if user has admin privileges"""
    return user.is_admin

# Goals System Hierarchy Functions
# Department to group report file mapping
DEPARTMENT_GROUP_MAPPING = {
    'MET': 'Mechanical_Metrology_data.json',
    'CMP': 'Core_Mechatronics_Production_data.json',
    # Add other departments as needed
}

def get_group_data_path(department_id):
    """Get the path to the group data file for a department"""
    filename = DEPARTMENT_GROUP_MAPPING.get(department_id)
    if not filename:
        return None
    return os.path.join('data', 'group_reports', filename)

def load_group_data(department_id):
    """Load group data from JSON file"""
    file_path = get_group_data_path(department_id)
    if not file_path or not os.path.exists(file_path):
        return None
    
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading group data for {department_id}: {e}")
        return None

def get_username_to_fullname_mapping(department_id):
    """Create mapping from database usernames to full names in group reports"""
    group_data = load_group_data(department_id)
    if not group_data:
        return {}
    
    # Get all users in the department from database
    users = User.query.filter_by(department_id=department_id).all()
    
    # Use hierarchy section - it's the single source of truth with all people and roles
    hierarchy = group_data.get('hierarchy', {})
    all_names = list(hierarchy.keys())  # Get all full names from hierarchy
    
    mapping = {}
    for user in users:
        full_name = find_matching_full_name(user.username, all_names)
        if full_name:
            mapping[user.username] = full_name
    
    return mapping

def find_matching_full_name(username, full_names):
    """Match username to full name using various strategies"""
    username_lower = username.lower()
    
    # Strategy 1: Check if username appears in any full name (without spaces)
    for name in full_names:
        name_no_spaces = name.lower().replace(' ', '')
        if username_lower in name_no_spaces:
            return name
    
    # Strategy 2: Check first letter + last name
    if len(username_lower) > 2:
        first_letter = username_lower[0]
        rest = username_lower[1:]
        for name in full_names:
            name_parts = name.lower().split()
            if len(name_parts) >= 2:
                if name_parts[0].startswith(first_letter) and rest in name_parts[-1]:
                    return name
    
    return None

def get_user_role_from_hierarchy(username, department_id):
    """Returns 'supervisor', 'group leader', or 'employee' based on JSON hierarchy"""
    group_data = load_group_data(department_id)
    if not group_data:
        # Fall back to database supervisor status
        user = User.query.filter_by(username=username, department_id=department_id).first()
        if user and user.is_supervisor:
            return 'supervisor'
        return 'employee'
    
    # Get username to full name mapping
    name_mapping = get_username_to_fullname_mapping(department_id)
    full_name = name_mapping.get(username)
    
    if not full_name:
        # Not found in group, fall back to database
        user = User.query.filter_by(username=username, department_id=department_id).first()
        if user and user.is_supervisor:
            return 'supervisor'
        return 'employee'
    
    # Check hierarchy section
    hierarchy = group_data.get('hierarchy', {})
    user_info = hierarchy.get(full_name, {})
    
    return user_info.get('role', 'employee')

def get_user_hierarchy_info(username, department_id):
    """Get user's complete hierarchy information"""
    role = get_user_role_from_hierarchy(username, department_id)
    
    group_data = load_group_data(department_id)
    if not group_data:
        return {'role': role, 'manages': [], 'reports_to': None}
    
    name_mapping = get_username_to_fullname_mapping(department_id)
    reverse_mapping = {v: k for k, v in name_mapping.items()}
    full_name = name_mapping.get(username)
    
    if not full_name:
        return {'role': role, 'manages': [], 'reports_to': None}
    
    # Get user info from hierarchy data
    hierarchy = group_data.get('hierarchy', {})
    user_info = hierarchy.get(full_name, {})
    
    # Convert managed full names to usernames
    manages_usernames = []
    for name in user_info.get('manages', []):
        username_mapped = reverse_mapping.get(name)
        if username_mapped:
            manages_usernames.append(username_mapped)
    
    # Convert reports_to full name to username
    reports_to_username = None
    if user_info.get('reports_to'):
        reports_to_username = reverse_mapping.get(user_info['reports_to'])
    
    return {
        'role': role,
        'full_name': full_name,
        'manages': manages_usernames,
        'manages_names': user_info.get('manages', []),
        'reports_to': reports_to_username,
        'reports_to_name': user_info.get('reports_to')
    }

def can_user_manage_goals_for(manager_username, employee_username, department_id):
    """Check if a user can manage goals for another user"""
    manager_info = get_user_hierarchy_info(manager_username, department_id)
    return employee_username in manager_info.get('manages', [])

def is_user_manager(user, department_id):
    """Check if a user is a manager (supervisor, group leader, or admin) using hierarchy-based detection"""
    if user.is_admin:
        return True
    
    # Use hierarchy-based role detection
    user_role = get_user_role_from_hierarchy(user.username, department_id)
    return user_role in ['supervisor', 'group leader']

@app.route('/debug-static')

def debug_static_paths():
    # Path to a known static file
    css_file = 'css/style.css'
    image_file = 'images/new-logo_header.webp'

    # How Flask generates the URL for it
    url_for_css = None
    try:
        url_for_css = url_for('static', filename=css_file)
    except Exception as e_css:
        url_for_css = f"Error generating URL for CSS: {str(e_css)}"

    url_for_image = None
    try:
        url_for_image = url_for('static', filename=image_file)
    except Exception as e_img:
        url_for_image = f"Error generating URL for image: {str(e_img)}"

    # The actual static folder Flask is configured to use
    actual_static_folder = current_app.static_folder

    # Check if the file exists at the path Flask would try to serve it from
    # Note: This is the internal path Flask sees.
    expected_css_path_on_disk = os.path.join(actual_static_folder, css_file)
    expected_image_path_on_disk = os.path.join(actual_static_folder, image_file)

    css_exists = os.path.exists(expected_css_path_on_disk)
    image_exists = os.path.exists(expected_image_path_on_disk)

    # What SCRIPT_NAME and APPLICATION_ROOT does Flask see for this request?
    script_name = request.environ.get('SCRIPT_NAME')
    application_root_config = current_app.config.get('APPLICATION_ROOT')

    return jsonify({
        "message": "Debug info for static file handling",
        "config_application_root": application_root_config,
        "environ_script_name": script_name,
        "url_for_css": url_for_css,
        "url_for_image": url_for_image,
        "flask_static_folder": actual_static_folder,
        "expected_css_disk_path": expected_css_path_on_disk,
        "css_file_exists_on_disk": css_exists,
        "expected_image_disk_path": expected_image_path_on_disk,
        "image_file_exists_on_disk": image_exists
    })
    
# Routes
@app.route('/')
def index():
    """Landing page with department list"""
    departments = Department.query.all()
    return render_template('index.html', departments=departments)


@app.route('/serve-local-file')
def serve_local_file():
    """
    Serve a local file from any location on the computer.
    This is primarily for serving Plotly charts saved outside the application.
    
    Usage: /serve-local-file?path=C:/Path/To/File.html
    """
    file_path = request.args.get('path')
    if not file_path:
        return "Error: No file path provided", 400
    
    try:
        # Normalize the file path to prevent directory traversal attacks
        file_path = os.path.normpath(file_path)
        
        # Verify the file exists and is accessible
        if not os.path.isfile(file_path):
            return f"Error: File not found: {file_path}", 404
        
        # Import send_file here to avoid circular imports
        from flask import send_file, Response
        
        # Handle HTML files specially
        if file_path.lower().endswith('.html'):
            try:
                # Try to read the file as text
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Create a response with the content
                response = Response(content, content_type='text/html')
                
                # Add headers to allow embedding, prevent caching, etc.
                response.headers['X-Frame-Options'] = 'ALLOWALL'
                response.headers['Access-Control-Allow-Origin'] = '*'
                response.headers['Cache-Control'] = 'no-store, must-revalidate'
                
                return response
            except UnicodeDecodeError:
                # If we can't decode as text, serve as binary
                return send_file(
                    file_path,
                    mimetype='text/html',
                    as_attachment=False,
                    download_name=os.path.basename(file_path)
                )
        
        # For all other file types, use send_file
        mimetype = None
        if file_path.endswith('.json'):
            mimetype = 'application/json'
        elif file_path.endswith('.js'):
            mimetype = 'application/javascript'
        elif file_path.endswith('.css'):
            mimetype = 'text/css'
        elif file_path.endswith('.png'):
            mimetype = 'image/png'
        elif file_path.endswith('.jpg') or file_path.endswith('.jpeg'):
            mimetype = 'image/jpeg'
        
        # Serve the file
        return send_file(
            file_path, 
            mimetype=mimetype,
            as_attachment=False,
            download_name=os.path.basename(file_path)
        )
        
    except Exception as e:
        app.logger.error(f"Error serving file {file_path}: {str(e)}")
        return f"Error serving file: {str(e)}", 500

@app.route('/login', methods=['GET', 'POST'])
@csrf.exempt
def login():
    """User login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            
            # Check if user needs to reset password
            if user.need_password_reset:
                flash('You must reset your password before continuing.', 'warning')
                return redirect(url_for('reset_password'))
                
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            
            # Redirect admin users to index, others to user dashboard
            if user.is_admin:
                return redirect(url_for('index'))
            else:
                return redirect(url_for('view_user_dashboard'))
        
        flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    """User logout"""
    logout_user()
    return redirect(url_for('index'))

@app.route('/department/<department_id>')
@login_required
def department(department_id):
    """Department dashboard page - redirects to view_department_dashboard for consistent routing"""
    return redirect(url_for('view_department_dashboard', department_id=department_id))

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration page"""
    # Redirect to login page as registration is only allowed by admins
    flash('User registration is restricted. Please contact an administrator.', 'warning')
    return redirect(url_for('login'))

# API Routes
@app.route('/api/auth', methods=['POST'])
def api_auth():
    """API endpoint for authentication"""
    auth = request.authorization
    
    if not auth:
        # Try to get from Authorization header (Basic auth)
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Basic '):
            import base64
            encoded = auth_header.split(' ')[1]
            decoded = base64.b64decode(encoded).decode('utf-8')
            username, password = decoded.split(':')
            auth = {'username': username, 'password': password}
    
    if not auth or not auth.get('username') or not auth.get('password'):
        return jsonify({'message': 'Authentication required'}), 401
    
    user = User.query.filter_by(username=auth.get('username')).first()
    
    if not user or not user.check_password(auth.get('password')):
        return jsonify({'message': 'Invalid credentials'}), 401
    
    if not user.is_supervisor and not user.is_admin:
        return jsonify({'message': 'Only supervisors or admins can publish content'}), 403
    
    # Generate token
    token = user.get_token()
    
    return jsonify({
        'message': 'Authentication successful',
        'token': token,
        'user_id': user.id,
        'username': user.username,
        'department_id': user.department_id,
        'is_supervisor': user.is_supervisor,
        'is_admin': user.is_admin
    })

@app.route('/api/departments', methods=['GET'])
@token_required
def api_departments(current_user):
    """API endpoint for fetching departments"""
    departments = Department.query.all()
    
    result = {
        'departments': [
            {
                'id': dept.id,
                'name': dept.name,
                'description': dept.description
            }
            for dept in departments
        ]
    }
    
    return jsonify(result)

@app.route('/api/departments/<department_id>/users', methods=['GET'])
def api_department_users(department_id):
    """API endpoint for fetching users in a specific department"""
    # Debug logging
    print(f"API request for users in department: {department_id}")
    
    # Check if user is authenticated
    if not current_user.is_authenticated:
        return jsonify({'message': 'Authentication required'}), 401
    
    # Check if department exists
    department = Department.query.get(department_id)
    if not department:
        print(f"Department not found: {department_id}")
        return jsonify({'message': 'Department not found'}), 404
    
    # Check if user has permission to view this department's users
    if not current_user.is_admin and not current_user.is_supervisor and current_user.department_id != department_id:
        print(f"User {current_user.username} not authorized to view users in department: {department_id}")
        return jsonify({'message': 'You are not authorized to view users in this department'}), 403
    
    # Get all users in the department
    users = User.query.filter_by(department_id=department_id).all()
    print(f"Found {len(users)} users in department {department_id}")
    
    result = {
        'users': [
            {
                'id': user.id,
                'name': user.username,
                'email': user.email,
                'is_supervisor': user.is_supervisor
            }
            for user in users
        ]
    }
    
    return jsonify(result)

@app.route('/api/publish', methods=['POST'])
@token_required
def api_publish(current_user):
    """API endpoint for publishing dashboard content"""
    if not current_user.is_supervisor and not current_user.is_admin:
        return jsonify({'message': 'Only supervisors or admins can publish content'}), 403
    
    data = request.json
    
    if not data:
        return jsonify({'message': 'No data provided'}), 400
    
    # Check if this is a clear operation
    clear_all_files = data.get('clear_all_files', False)
    
    # Only clear external plots if not explicitly provided in the request
    # This allows the clear_dashboard function to preserve external plots
    if 'external_plots' in data and not data.get('external_plots') and not clear_all_files:
        data['external_plots'] = []  # Start with empty list only for regular publish operations
    
    department_id = data.get('department_id')
    
    if not department_id:
        return jsonify({'message': 'Department ID is required'}), 400
    
    # Get page target information
    page_target = data.get('page_target', 'department')
    target_user_id = data.get('target_user_id') if page_target == 'user' else None
    
    # Check if department exists
    department = Department.query.get(department_id)
    
    if not department:
        # Create department if it doesn't exist
        department = Department(
            id=department_id,
            name=f"Department {department_id}",
            description="Auto-created department"
        )
        db.session.add(department)
        db.session.commit()
    
    # Check if user is authorized for this department
    if not current_user.is_admin and not is_supervisor(current_user, department_id):
        return jsonify({'message': 'You are not authorized to publish for this department'}), 403
    
    # If publishing to a user page, check if the user exists and belongs to the department
    if page_target == 'user' and target_user_id:
        target_user = User.query.get(target_user_id)
        if not target_user:
            return jsonify({'message': 'Target user not found'}), 404
        if target_user.department_id != department_id:
            return jsonify({'message': 'Target user does not belong to this department'}), 400
    
    # Check if dashboard already exists for this target
    if page_target == 'department':
        existing_dashboard = Dashboard.query.filter_by(
            department_id=department_id,
            page_target='department'
        ).first()
    else:
        existing_dashboard = Dashboard.query.filter_by(
            department_id=department_id,
            page_target='user',
            target_user_id=target_user_id
        ).first()
    
    # Update existing dashboard or create a new one
    if existing_dashboard:
        dashboard = existing_dashboard
        dashboard.title = data.get('page_title', 'Dashboard')
        dashboard.description = data.get('page_description', '')
        dashboard.updated_at = datetime.now(UTC)
    else:
        # Create a new dashboard
        dashboard = Dashboard(
            department_id=department_id,
            title=data.get('page_title', 'Dashboard'),
            description=data.get('page_description', ''),
            content_path=f"{department_id}/{'users/' + target_user.username if page_target == 'user' else 'department'}",
            page_target=page_target,
            target_user_id=target_user_id
        )
        db.session.add(dashboard)
    
    db.session.commit()
    
    # Create content directory
    content_dir = dashboard.get_content_dir()
    os.makedirs(content_dir, exist_ok=True)
    
    # Check if this is a clear operation
    clear_all_files = data.get('clear_all_files', False)
    
    # Clear existing content directory to remove old plots
    if os.path.exists(content_dir):
        print(f"Clearing content in directory: {content_dir} for {page_target} dashboard")
        for file in os.listdir(content_dir):
            file_path = os.path.join(content_dir, file)
            if os.path.isfile(file_path):
                # If clear_all_files is True, delete all files except dashboard.json
                # Otherwise, only delete non-JSON files if we're not in a clear operation
                if clear_all_files:
                    if file != 'dashboard.json':
                        try:
                            os.remove(file_path)
                            print(f"Deleted file: {file_path}")
                        except Exception as e:
                            print(f"Error removing file {file_path}: {str(e)}")
                elif not file.endswith('.json'):
                    try:
                        os.remove(file_path)
                        print(f"Deleted non-JSON file: {file_path}")
                    except Exception as e:
                        print(f"Error removing file {file_path}: {str(e)}")
    
    # Save dashboard data
    dashboard_data = {
        'id': dashboard.id,
        'department_id': department_id,
        'title': dashboard.title,
        'description': dashboard.description,
        'created_at': dashboard.created_at.isoformat(),
        'updated_at': dashboard.updated_at.isoformat(),
        'page_target': dashboard.page_target,
        'target_user_id': dashboard.target_user_id,
        'plots': [],
        'external_plots': data.get('external_plots', []),
        'content_dir': content_dir  # Add content directory for Google Charts processing
    }
    
    # If this is just a clear operation, don't process plots
    if not clear_all_files:
        # Save local plots
        for plot in data.get('plots', []):
            filename = secure_filename(plot.get('filename', ''))
            if filename:
                # Save plot content
                with open(os.path.join(content_dir, filename), 'w', encoding='utf-8') as f:
                    f.write(plot.get('content', ''))
                
                # Add to dashboard data
                dashboard_data['plots'].append({
                    'filename': filename,
                    'description': plot.get('description', '')
                })
    
    # Generate index.html
    index_html = generate_dashboard_html(dashboard_data)
    with open(os.path.join(content_dir, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(index_html)
    
    # Save dashboard metadata
    with open(os.path.join(content_dir, 'dashboard.json'), 'w', encoding='utf-8') as f:
        json.dump(dashboard_data, f, indent=4, ensure_ascii=False)
    
    return jsonify({
        'message': 'Dashboard published successfully',
        'dashboard_id': dashboard.id,
        'department_id': department_id
    })

def generate_dashboard_html(dashboard_data):
    """Generate HTML for the dashboard"""
    title = dashboard_data.get('title', 'Department Dashboard')
    description = dashboard_data.get('description', '')
    plots = dashboard_data.get('plots', [])
    external_plots = dashboard_data.get('external_plots', [])
    
    # Generate a unique timestamp for cache busting
    cache_buster = int(datetime.now(UTC).timestamp())
    
    # Process Google Charts to create separate HTML files
    content_dir = dashboard_data.get('content_dir', '')
    if content_dir and external_plots:
        for i, plot in enumerate(external_plots):
            if 'iframe_html' in plot and 'docs.google.com/spreadsheets' in plot['iframe_html']:
                # Extract the src URL
                import re
                src_match = re.search(r'src="([^"]+)"', plot['iframe_html'])
                if src_match:
                    src_url = src_match.group(1)
                    
                    # Add cache busting parameter to the URL if it doesn't already have one
                    if '?' in src_url:
                        src_url += f"&_cb={cache_buster}&rand={cache_buster}"
                    else:
                        src_url += f"?_cb={cache_buster}&rand={cache_buster}"
                    
                    # Create a standalone HTML file for this chart
                    chart_filename = f"google_chart_{i}_{cache_buster}.html"
                    chart_html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <title>{plot.get('title', 'Google Chart')}</title>
    <script src="https://ajax.googleapis.com/ajax/libs/jquery/1.12.0/jquery.min.js"></script>
    <script>
    // Function to better handle Google Charts rendering
    $(function() {{
        // Wait for iframe to load
        $('iframe').on('load', function() {{
            try {{
                // Try to access iframe contents
                var $iframe = $(this);
                var iframeContents = $iframe.contents();
                
                // Find chart container in the iframe
                var $chart = iframeContents.find('#embed_chart');
                if ($chart.length) {{
                    // Try to directly modify chart size if possible
                    $chart.css({{
                        'width': '100%',
                        'height': '100%',
                        'max-width': 'none',
                        'max-height': 'none'
                    }});
                    console.log("Applied chart sizing");
                }}
            }} catch(e) {{
                console.log("Could not access iframe contents due to cross-origin restrictions");
            }}
        }});
    }});
    </script>
    <style>
        body, html {{
            margin: 0;
            padding: 0;
            width: 100%;
            height: 100%;
            overflow: hidden;
        }}
        #wrapper {{
            width: 100%;
            height: 100vh;
            overflow: hidden;
            position: relative;
        }}
        iframe {{
            width: 100%;
            height: 100%;
            border: none;
            overflow: hidden;
        }}
    </style>
</head>
<body>
    <div id="wrapper">
        <iframe src="{src_url}" frameborder="0" allowfullscreen="true" style="border: 0; width:100%; height:100%; overflow: hidden;"></iframe>
    </div>
</body>
</html>"""
                    
                    # Save the chart HTML file
                    try:
                        with open(os.path.join(content_dir, chart_filename), 'w', encoding='utf-8') as f:
                            f.write(chart_html)
                        
                        # Update the plot to use the local file instead
                        plot['url'] = chart_filename + f"?_cb={cache_buster}&rand={int(datetime.now(UTC).timestamp())}"
                        plot.pop('iframe_html', None)
                    except Exception as e:
                        print(f"Error creating Google Chart file: {str(e)}")
    
    # Prepare the template context
    template_context = {
        'title': title,
        'description': description,
        'updated_at': dashboard_data.get('updated_at', datetime.now(UTC).isoformat()),
        'plots': [],
        'external_plots': []
    }
    
    # Format local plots for the template
    for plot in plots:
        plot_title = plot.get('filename', '').replace('.html', '').replace('_', ' ').title()
        plot_description = plot.get('description', '')
        filename = plot.get('filename', '')
        
        # Add cache busting parameter to the URL
        cache_buster_param = f"?_cb={int(datetime.now(UTC).timestamp())}"
        
        template_context['plots'].append({
            'title': plot_title,
            'description': plot_description,
            'src': filename + cache_buster_param
        })
    
    # Format external plots for the template
    for plot in external_plots:
        title = plot.get('title', 'External Plot')
        description = plot.get('description', '')
        url = plot.get('url', '')
        
        # Add cache busting parameter if not already present
        if '?' not in url:
            url += f"?_cb={int(datetime.now(UTC).timestamp())}"
        elif '_cb=' not in url:
            url += f"&_cb={int(datetime.now(UTC).timestamp())}"
        
        template_context['external_plots'].append({
            'title': title,
            'description': description,
            'url': url
        })
    
    # Use Flask's render_template function to render the dashboard
    try:
        # First try using Flask's render_template
        from flask import render_template_string
        
        # Get template from the centralized location
        template = get_template('dashboard_template.html')
        template_content = template.render(**template_context)
        return template_content
    except Exception as e:
        print(f"Error using template: {str(e)}")
        # Fall back to our custom template renderer
        renderer = TemplateRenderer()
        return renderer.render_dashboard(template_context)

@app.route('/content/<path:filename>')
@login_required
def serve_content(filename):
    """Serve dashboard content files"""
    # Extract department ID from the path
    parts = filename.split('/')
    if len(parts) < 2:
        return "Invalid path", 404
    
    department_id = parts[0]
    
    # Check if user has access to this department
    if not current_user.is_admin and not current_user.is_supervisor and current_user.department_id != department_id:
        return "Access denied", 403
    
    # Get the file from the content directory
    response = send_from_directory(app.config['CONTENT_DIR'], filename)
    
    # Add cache control headers to prevent caching
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    
    return response

# Admin routes
@app.route('/admin')
@login_required
def admin_dashboard():
    """Admin dashboard page"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    # Get counts for dashboard
    department_count = Department.query.count()
    user_count = User.query.count()
    dashboard_count = Dashboard.query.count()
    
    return render_template('admin_dashboard.html', 
                          department_count=department_count,
                          user_count=user_count,
                          dashboard_count=dashboard_count)

@app.route('/admin/departments')
@login_required
def admin_departments():
    """Department management page"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    departments = Department.query.all()
    return render_template('admin_departments.html', departments=departments)

@app.route('/admin/departments/add', methods=['GET', 'POST'])
@login_required
def admin_department_add():
    """Add department page"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    form = DepartmentForm()
    
    if form.validate_on_submit():
        department = Department(
            id=form.id.data,
            name=form.name.data,
            description=form.description.data,
            apps_script_url=form.apps_script_url.data
        )
        db.session.add(department)
        db.session.commit()
        
        flash('Department added successfully!', 'success')
        return redirect(url_for('admin_departments'))
    
    return render_template('admin_department_form.html', form=form, title='Add Department')

@app.route('/admin/departments/edit/<department_id>', methods=['GET', 'POST'])
@login_required
def admin_department_edit(department_id):
    """Edit department page"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    department = Department.query.get_or_404(department_id)
    form = DepartmentForm(original_id=department.id)
    
    if form.validate_on_submit():
        department.id = form.id.data
        department.name = form.name.data
        department.description = form.description.data
        department.apps_script_url = form.apps_script_url.data
        db.session.commit()
        
        flash('Department updated successfully!', 'success')
        return redirect(url_for('admin_departments'))
    elif request.method == 'GET':
        form.id.data = department.id
        form.name.data = department.name
        form.description.data = department.description
        form.apps_script_url.data = department.apps_script_url
    
    return render_template('admin_department_form.html', form=form, title='Edit Department')

@app.route('/admin/departments/delete/<department_id>')
@login_required
def admin_department_delete(department_id):
    """Delete department"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    department = Department.query.get_or_404(department_id)
    
    # Check if department has users
    if department.users:
        flash('Cannot delete department with assigned users. Reassign users first.', 'danger')
        return redirect(url_for('admin_departments'))
    
    # Check if department has dashboards
    if department.dashboards:
        flash('Cannot delete department with dashboards. Delete dashboards first.', 'danger')
        return redirect(url_for('admin_departments'))
    
    db.session.delete(department)
    db.session.commit()
    
    flash('Department deleted successfully!', 'success')
    return redirect(url_for('admin_departments'))

@app.route('/admin/users')
@login_required
def admin_users():
    """User management page"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    # Get filter parameters
    department_id = request.args.get('department')
    
    # Query users based on filters
    if department_id:
        users = User.query.filter_by(department_id=department_id).all()
    else:
        users = User.query.all()
    
    # Get all departments for the filter dropdown
    departments = Department.query.all()
    
    return render_template('admin/users.html', users=users, departments=departments)

@app.route('/admin/users/add', methods=['GET', 'POST'])
@login_required
def admin_user_add():
    """Add user page"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('Access denied. Admin privileges required.', 'danger')
        return redirect(url_for('index'))
    
    # Get all departments for the dropdown
    departments = Department.query.all()
    
    # Create form and populate department choices
    form = UserForm()
    form.department.choices = [(dept.id, dept.name) for dept in departments]
    form.department.choices.insert(0, ('', 'Select Department'))
    
    if form.validate_on_submit():
        # Handle department ID with case sensitivity
        department_id = None
        if form.department.data:
            # Try to find the department with exact case
            dept = Department.query.get(form.department.data)
            if dept:
                department_id = dept.id
            else:
                # Try case-insensitive search
                dept = Department.query.filter(db.func.upper(Department.id) == form.department.data.upper()).first()
                if dept:
                    department_id = dept.id
        
        # Create new user with hashed password
        user = User(
            username=form.username.data,
            email=form.email.data,
            department_id=department_id,
            is_supervisor=form.is_supervisor.data,
            is_admin=form.is_admin.data,
            need_password_reset=True  # New users need to reset their password on first login
        )
        user.set_password(form.password.data)
        
        # Add user to database
        db.session.add(user)
        db.session.commit()
        
        flash('User added successfully!', 'success')
        return redirect(url_for('admin_users'))
    
    return render_template('admin/user_form.html', form=form, title='Add User', user=None)

@app.route('/admin/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
def admin_user_edit(user_id):
    if not current_user.is_admin:
        flash('Access denied. Admin privileges required.', 'danger')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    print(f"\n=== Starting user edit for {user.username} ===")
    print(f"Current user state - is_supervisor: {user.is_supervisor}, is_admin: {user.is_admin}")
    
    form = UserForm(original_username=user.username)
    form.department.choices = [(d.id, d.name) for d in Department.query.all()]
    
    if form.validate_on_submit():
        print("\nForm submitted successfully")
        print(f"Form data - is_supervisor: {form.is_supervisor.data}, is_admin: {form.is_admin.data}")
        
        try:
            # Update user fields
            user.username = form.username.data
            user.email = form.email.data
            user.department_id = form.department.data
            user.is_supervisor = form.is_supervisor.data
            user.is_admin = form.is_admin.data
            
            print(f"Updated user state - is_supervisor: {user.is_supervisor}, is_admin: {user.is_admin}")
            
            if form.reset_password.data:
                user.set_password(form.password.data)
                user.need_password_reset = True
                flash(f'Password reset required for {user.username} on next login.', 'info')
            
            db.session.commit()
            print("Database commit successful")
            flash('User updated successfully.', 'success')
            return redirect(url_for('admin_users'))
        except Exception as e:
            print(f"\nError updating user: {str(e)}")
            db.session.rollback()
            flash(f'Error updating user: {str(e)}', 'danger')
    else:
        print("\nForm validation errors:")
        for field, errors in form.errors.items():
            print(f"{field}: {errors}")
            # Flash each validation error
            for error in errors:
                flash(f"{field.title()}: {error}", 'danger')
    
    # Populate form with user data
    form.username.data = user.username
    form.email.data = user.email
    form.department.data = user.department_id
    form.is_supervisor.data = user.is_supervisor
    form.is_admin.data = user.is_admin
    
    return render_template('admin/user_form.html', form=form, user=user)

@app.route('/admin/users/delete/<int:user_id>')
@login_required
def admin_user_delete(user_id):
    """Delete user"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    # Get the user
    user = User.query.get_or_404(user_id)
    
    # Prevent deleting yourself
    if user.id == current_user.id:
        flash('You cannot delete your own account.', 'danger')
        return redirect(url_for('admin_users'))
    
    # Check if user has personal dashboards
    if user.dashboards:
        flash('Cannot delete user with personal dashboards. Delete dashboards first.', 'danger')
        return redirect(url_for('admin_users'))
    
    # Delete user
    db.session.delete(user)
    db.session.commit()
    
    flash('User deleted successfully!', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/users/toggle-supervisor/<int:user_id>')
@login_required
def admin_user_toggle_supervisor(user_id):
    """Toggle supervisor status"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    # Get the user
    user = User.query.get_or_404(user_id)
    print(f"Toggling supervisor status for user: {user.username}, current is_supervisor: {user.is_supervisor}")
    
    # Prevent changing your own status
    if user.id == current_user.id:
        flash('You cannot change your own admin status.', 'danger')
        return redirect(url_for('admin_users'))
    
    # Toggle supervisor status
    user.is_supervisor = not user.is_supervisor
    print(f"New supervisor status for user: {user.username}, is_supervisor: {user.is_supervisor}")
    
    try:
        db.session.commit()
        print(f"Supervisor status updated successfully for user: {user.username}, is_supervisor: {user.is_supervisor}")
        
        if user.is_supervisor:
            flash(f'User {user.username} is now a Supervisor.', 'success')
        else:
            flash(f'User {user.username} is no longer a Supervisor.', 'success')
    except Exception as e:
        db.session.rollback()
        print(f"Error updating supervisor status: {str(e)}")
        flash(f'Error updating supervisor status: {str(e)}', 'danger')
    
    return redirect(url_for('admin_users'))

@app.route('/admin/users/toggle-admin/<int:user_id>')
@login_required
def admin_user_toggle_admin(user_id):
    """Toggle admin status"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('You do not have permission to access the admin dashboard', 'danger')
        return redirect(url_for('index'))
    
    # Get the user
    user = User.query.get_or_404(user_id)
    
    # Prevent changing your own status
    if user.id == current_user.id:
        flash('You cannot change your own admin status.', 'danger')
        return redirect(url_for('admin_users'))
    
    # Toggle admin status
    user.is_admin = not user.is_admin
    db.session.commit()
    
    if user.is_admin:
        flash(f'User {user.username} is now an Admin.', 'success')
    else:
        flash(f'User {user.username} is no longer an Admin.', 'success')
    
    return redirect(url_for('admin_users'))

# Dashboard access middleware
def dashboard_access_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        dashboard_id = kwargs.get('dashboard_id')
        if not dashboard_id:
            flash('Dashboard not found', 'danger')
            return redirect(url_for('index'))
            
        dashboard = Dashboard.query.get_or_404(dashboard_id)
        
        # Admins can access all dashboards
        if current_user.is_admin:
            return f(*args, **kwargs)
            
        # Supervisors can access dashboards of users in their department
        if current_user.is_supervisor and current_user.department_id == dashboard.department_id:
            return f(*args, **kwargs)
            
        # Department dashboards can be accessed by anyone in the department
        if dashboard.page_target == 'department' and current_user.department_id == dashboard.department_id:
            return f(*args, **kwargs)
            
        # User dashboards can only be accessed by the target user
        if dashboard.page_target == 'user' and current_user.id == dashboard.target_user_id:
            return f(*args, **kwargs)
            
        flash('You do not have permission to access this dashboard', 'danger')
        return redirect(url_for('index'))
    return decorated_function

# Dashboard routes
@app.route('/departments/<department_id>/dashboard')
@login_required
def view_department_dashboard(department_id):
    """View a department's dashboard"""
    # Check if user has access to this department
    if not current_user.is_admin and not current_user.is_supervisor and current_user.department_id != department_id:
        flash('You do not have permission to view this department\'s dashboard', 'danger')
        return redirect(url_for('index'))
    
    # Get the department
    department = Department.query.get_or_404(department_id)
    
    # Get the department dashboard
    dashboard = Dashboard.query.filter_by(
        department_id=department_id,
        page_target='department'
    ).first()
    
    if not dashboard:
        flash('No dashboard found for this department', 'warning')
        return redirect(url_for('index'))
    
    # Get the dashboard content
    content_dir = dashboard.get_content_dir()
    json_path = os.path.join(content_dir, 'dashboard.json')
    
    if not os.path.exists(json_path):
        flash('Dashboard data not found', 'warning')
        return redirect(url_for('index'))
    
    # Read the dashboard data
    with open(json_path, 'r', encoding='utf-8') as f:
        content = json.load(f)
    
    # Check for cache-busting parameters
    force_refresh = False
    if request.args.get('_cb') or request.args.get('rand'):
        force_refresh = True
    
    return render_template('dashboard.html', 
                          dashboard=dashboard, 
                          department=department,
                          content=content,
                          force_refresh=force_refresh)

@app.route('/user/dashboard')
@login_required
def view_user_dashboard():
    """View the current user's personal dashboard"""
    # Get the user's department
    department = None
    if current_user.department_id:
        department = Department.query.get(current_user.department_id)
    
    # Get the user's personal dashboard
    dashboard = Dashboard.query.filter_by(
        department_id=current_user.department_id,
        page_target='user',
        target_user_id=current_user.id
    ).first() if current_user.department_id else None
    
    # Get the user's full name
    full_name = get_user_full_name(current_user.username, current_user.department_id)
    
    if not dashboard:
        # If the user doesn't have a personal dashboard, show a placeholder
        return render_template('user_dashboard_placeholder.html', 
                              department=department,
                              username=current_user.username,
                              full_name=full_name)
    
    # Get the dashboard content using the unified method
    content = dashboard.get_user_dashboard_content()
    
    if not content:
        # If the dashboard exists but doesn't have content, show placeholder
        return render_template('user_dashboard_placeholder.html', 
                              department=department,
                              username=current_user.username,
                              full_name=full_name)
    
    return render_template('user_dashboard.html', 
                      dashboard=dashboard, 
                      department=department,
                      content=content,
                      full_name=full_name)

@app.route('/goals')
@login_required
def goals_page():
    """Main goals management page"""
    if not current_user.department_id and not current_user.is_admin:
        flash('You must be assigned to a department to access goals.', 'warning')
        return redirect(url_for('index'))
    
    # Determine effective department for admin users  
    effective_dept = current_user.department_id if current_user.department_id in ['MET', 'CMP'] else 'MET'
    
    # Get user hierarchy info
    hierarchy_info = get_user_hierarchy_info(current_user.username, effective_dept)
    name_mapping = get_username_to_fullname_mapping(effective_dept)
    
    # For admins, use their actual info rather than department hierarchy
    if current_user.is_admin:
        # Try to get admin's full name from department config, fall back to username
        admin_full_name = get_user_full_name(current_user.username, effective_dept)
        user_data = {
            'id': current_user.id,
            'username': current_user.username,
            'full_name': admin_full_name or current_user.username,
            'role': 'admin',
            'is_supervisor': False,  # Don't show supervisor badge for admins
            'is_group_leader': False,  # Don't show group leader badge for admins
            'department_id': effective_dept,  # Use effective department for template
            'manages': [],  # Admins manage via role switching
            'manages_names': []
        }
    else:
        user_data = {
            'id': current_user.id,
            'username': current_user.username,
            'full_name': name_mapping.get(current_user.username, current_user.username),
            'role': hierarchy_info['role'],
            'is_supervisor': hierarchy_info['role'] == 'supervisor',
            'is_group_leader': hierarchy_info['role'] == 'group leader',
            'department_id': effective_dept,
            'manages': hierarchy_info.get('manages', []),
            'manages_names': hierarchy_info.get('manages_names', [])
        }
    
    return render_template('goals.html', user=user_data, current_user=current_user)

@app.route('/admin/dashboards')
@login_required
def admin_dashboards():
    """Admin view of all dashboards"""
    if not current_user.is_admin:
        flash('Only admins can access the admin area', 'danger')
        return redirect(url_for('index'))
    
    # Get all dashboards
    department_dashboards = Dashboard.query.filter_by(page_target='department').all()
    user_dashboards = Dashboard.query.filter_by(page_target='user').all()
    
    return render_template('admin/dashboards.html', 
                          department_dashboards=department_dashboards,
                          user_dashboards=user_dashboards)

@app.route('/admin/training')
@login_required
def admin_training():
    """Admin training management page"""
    if not current_user.is_admin:
        flash('Only admins can access the admin area', 'danger')
        return redirect(url_for('index'))
    
    # Get all departments
    departments = Department.query.all()
    
    # Get selected department from query params
    selected_department = request.args.get('department')
    training_matrices = {}
    
    if selected_department:
        # Get available training matrices for the selected department
        training_matrices = get_training_matrices_for_department(selected_department)
    
    return render_template('admin/training.html', 
                          departments=departments,
                          selected_department=selected_department,
                          training_matrices=training_matrices)

def get_training_matrices_for_department(department_id):
    """Get available training matrices for a department"""
    matrices = {
        'department_matrices': [],
        'individual_matrices': {}
    }
    
    # Check if department has training data (currently only MET)
    if department_id != 'MET':
        return matrices
    
    # Get department matrix files
    dept_charts_dir = Path(app.root_path) / 'static' / 'charts' / department_id.lower()
    if dept_charts_dir.exists():
        # Look for department training matrices
        for file_path in dept_charts_dir.glob('DEPARTMENT_*_latest.html'):
            category_name = file_path.stem.replace('DEPARTMENT_', '').replace('_latest', '').replace('_', ' ')
            matrices['department_matrices'].append({
                'category': category_name,
                'file_path': str(file_path.relative_to(Path(app.root_path) / 'static')),
                'url': url_for('static', filename=str(file_path.relative_to(Path(app.root_path) / 'static')))
            })
        
        # Look for individual training matrices in users subdirectories
        users_dir = dept_charts_dir / 'users'
        if users_dir.exists():
            for user_dir in users_dir.iterdir():
                if user_dir.is_dir():
                    username = user_dir.name
                    matrices['individual_matrices'][username] = []
                    
                    for file_path in user_dir.glob('INDIVIDUAL_*_latest.html'):
                        category_name = file_path.stem.replace('INDIVIDUAL_', '').replace('_latest', '').replace('_', ' ')
                        matrices['individual_matrices'][username].append({
                            'category': category_name,
                            'file_path': str(file_path.relative_to(Path(app.root_path) / 'static')),
                            'url': url_for('static', filename=str(file_path.relative_to(Path(app.root_path) / 'static')))
                        })
    
    return matrices

@app.route('/admin/dashboards/create/<dashboard_type>', methods=['GET', 'POST'])
@login_required
def admin_dashboard_create(dashboard_type):
    """Create a new dashboard (department or user)"""
    if not current_user.is_supervisor:
        flash('Only supervisors can access this area', 'danger')
        return redirect(url_for('index'))
    
    if dashboard_type not in ['department', 'user']:
        flash('Invalid dashboard type', 'danger')
        return redirect(url_for('admin_dashboards'))
    
    # Debug all incoming data
    if request.method == 'POST':
        print("\n======= CREATE FORM SUBMISSION DEBUG =======")
        print("Form data received:", dict(request.form))
        print("=======================================\n")
    
    # For POST requests, process form data directly
    if request.method == 'POST' and 'title' in request.form and 'department_id' in request.form:
        try:
            # Get form data
            department_id = request.form.get('department_id')
            title = request.form.get('title')
            description = request.form.get('description')
            target_user_id = request.form.get('target_user_id') if dashboard_type == 'user' else None
            
            # Basic validation
            if not department_id or not title:
                flash('Department and title are required', 'danger')
                return redirect(request.url)
            
            # Check if department exists
            department = Department.query.get(department_id)
            if not department:
                flash('Department not found', 'danger')
                return redirect(request.url)
            
            # If user dashboard, check if user exists and belongs to department
            if dashboard_type == 'user' and target_user_id:
                target_user = User.query.get(target_user_id)
                if not target_user:
                    flash('User not found', 'danger')
                    return redirect(request.url)
                if target_user.department_id != department_id:
                    flash('User does not belong to selected department', 'danger')
                    return redirect(request.url)
            
            # Create dashboard
            dashboard = Dashboard(
                department_id=department_id,
                title=title,
                description=description,
                content_path=f"{department_id}/{'users/' + target_user.username if dashboard_type == 'user' else 'department'}",
                page_target=dashboard_type,
                target_user_id=target_user_id
            )
            
            # Save to database
            db.session.add(dashboard)
            db.session.commit()
            
            # Create content directory
            content_dir = dashboard.get_content_dir()
            os.makedirs(content_dir, exist_ok=True)
            
            # Create empty index.html
            with open(os.path.join(content_dir, 'index.html'), 'w', encoding='utf-8') as f:
                f.write('<h1>Dashboard Content</h1><p>This dashboard has no content yet.</p>')
            
            # Success message and redirect
            flash('Dashboard created successfully', 'success')
            return redirect(url_for('admin_dashboards'))
            
        except Exception as e:
            print(f"ERROR CREATING DASHBOARD: {str(e)}")
            flash(f'Error creating dashboard: {str(e)}', 'danger')
            db.session.rollback()
    
    # Create form for rendering only
    form = DashboardCreateForm(dashboard_type=dashboard_type)
    
    # Populate form choices
    departments = Department.query.all()
    form.department_id.choices = [(str(d.id), d.name) for d in departments]
    
    # For user dashboards, populate the users dropdown
    if dashboard_type == 'user':
        users = User.query.all()
        form.target_user_id.choices = [(u.id, u.username) for u in users]
    
    return render_template('admin/dashboard_form.html', 
                          form=form,
                          dashboard_type=dashboard_type,
                          departments=departments,
                          users=User.query.all() if dashboard_type == 'user' else None,
                          dashboard=None,
                          title=f"Create {dashboard_type.capitalize()} Dashboard")

@app.route('/admin/dashboards/edit/<int:dashboard_id>', methods=['GET', 'POST'])
@login_required
def admin_dashboard_edit(dashboard_id):
    """Edit an existing dashboard"""
    if not current_user.is_supervisor:
        flash('Only supervisors can access this area', 'danger')
        return redirect(url_for('index'))
    
    # Get the dashboard
    dashboard = Dashboard.query.get_or_404(dashboard_id)
    
    # Debug all incoming data
    if request.method == 'POST':
        print("\n======= EDIT FORM SUBMISSION DEBUG =======")
        print("Form data received:", dict(request.form))
        print("=======================================\n")
    
    # For POST requests, process form data directly
    if request.method == 'POST' and 'title' in request.form:
        try:
            # Get form data
            title = request.form.get('title')
            description = request.form.get('description')
            
            # Basic validation
            if not title:
                flash('Title is required', 'danger')
                return redirect(request.url)
            
            # For user dashboards, handle target user changes
            if dashboard.page_target == 'user' and 'target_user_id' in request.form:
                new_target_user_id = request.form.get('target_user_id')
                if new_target_user_id and int(new_target_user_id) != dashboard.target_user_id:
                    # Check if user exists and belongs to department
                    target_user = User.query.get(new_target_user_id)
                    if not target_user:
                        flash('User not found', 'danger')
                        return redirect(request.url)
                    
                    if target_user.department_id != dashboard.department_id:
                        flash('User does not belong to selected department', 'danger')
                        return redirect(request.url)
                    
                    # Update target user and content path
                    dashboard.target_user_id = int(new_target_user_id)
                    dashboard.content_path = f"{dashboard.department_id}/users/{target_user.username}"
            
            # Update dashboard with form data
            dashboard.title = title
            dashboard.description = description
            dashboard.updated_at = datetime.now(UTC)
            
            # Save changes
            db.session.commit()
            
            # Success message and redirect
            flash('Dashboard updated successfully', 'success')
            return redirect(url_for('admin_dashboards'))
            
        except Exception as e:
            print(f"ERROR SAVING DASHBOARD: {str(e)}")
            flash(f'Error saving dashboard: {str(e)}', 'danger')
            db.session.rollback()
    
    # Create form for rendering/validation only
    form = DashboardCreateForm(dashboard_type=dashboard.page_target)
    
    # Populate form choices
    departments = Department.query.all()
    form.department_id.choices = [(str(d.id), d.name) for d in departments]
    
    # For user dashboards, populate the users dropdown
    if dashboard.page_target == 'user':
        users = User.query.filter_by(department_id=dashboard.department_id).all()
        form.target_user_id.choices = [(u.id, u.username) for u in users]
    
    # Populate form with existing dashboard data
    form.department_id.data = str(dashboard.department_id)
    form.title.data = dashboard.title
    form.description.data = dashboard.description
    if dashboard.page_target == 'user' and dashboard.target_user_id:
        form.target_user_id.data = dashboard.target_user_id
    
    return render_template('admin/dashboard_form.html', 
                          form=form,
                          dashboard_type=dashboard.page_target,
                          departments=departments,
                          users=User.query.filter_by(department_id=dashboard.department_id).all() if dashboard.page_target == 'user' else None,
                          dashboard=dashboard,
                          title=f"Edit Dashboard")

@app.route('/admin/dashboards/delete/<int:dashboard_id>')
@login_required
def admin_dashboard_delete(dashboard_id):
    """Delete a dashboard"""
    if not current_user.is_supervisor:
        flash('Only supervisors can access this area', 'danger')
        return redirect(url_for('index'))
    
    # Get the dashboard
    dashboard = Dashboard.query.get_or_404(dashboard_id)
    
    # Delete dashboard content
    content_dir = dashboard.get_content_dir()
    if os.path.exists(content_dir):
        import shutil
        shutil.rmtree(content_dir)
    
    # Delete dashboard from database
    db.session.delete(dashboard)
    db.session.commit()
    
    flash('Dashboard deleted successfully', 'success')
    return redirect(url_for('admin_dashboards'))

@app.route('/admin/user-dashboard/<int:dashboard_id>')
@login_required
def view_user_dashboard_admin(dashboard_id):
    """Admin view of a specific user dashboard"""
    # Get the dashboard
    dashboard = Dashboard.query.get_or_404(dashboard_id)
    
    # Verify it's a user dashboard
    if dashboard.page_target != 'user':
        flash('This is not a user dashboard', 'danger')
        return redirect(url_for('admin_dashboards'))
    
    # Check access permissions
    if not (current_user.is_admin or 
            (current_user.is_supervisor and current_user.department_id == dashboard.department_id) or
            (current_user.id == dashboard.target_user_id)):
        flash('You do not have permission to view this dashboard', 'danger')
        return redirect(url_for('view_user_dashboard'))
    
    # Get the dashboard content
    content = dashboard.get_user_dashboard_content()
    
    if not content:
        flash('Dashboard content not found', 'warning')
        return redirect(url_for('admin_dashboards'))
    
    department = Department.query.get(dashboard.department_id)
    target_user = User.query.get(dashboard.target_user_id)
    
    # Get the target user's full name
    full_name = get_user_full_name(target_user.username, department.id)
    
    # Determine the back URL based on user role
    if current_user.is_admin and current_user.department_id != dashboard.department_id:
        back_url = url_for('admin_dashboards')
    elif current_user.is_supervisor and current_user.department_id == dashboard.department_id:
        back_url = url_for('department_user_dashboards', department_id=dashboard.department_id)
    else:
        back_url = url_for('view_user_dashboard')
    
    return render_template('user_dashboard.html', 
                           dashboard=dashboard, 
                           department=department,
                           content=content,
                           is_personal=False,
                           is_admin_view=True,
                           target_user=target_user,
                           full_name=full_name,
                           back_url=back_url)

@app.route('/department/<department_id>/user-dashboards')
@login_required
def department_user_dashboards(department_id):
    """List all user dashboards for a department (for supervisors)"""
    department = Department.query.get_or_404(department_id)
    
    # Check if user has access to view user dashboards for this department
    if not current_user.is_admin and not (current_user.is_supervisor and current_user.department_id == department_id):
        flash('You do not have permission to view user dashboards for this department', 'danger')
        return redirect(url_for('index'))
    
    # Get all users in this department
    users = User.query.filter_by(department_id=department_id).all()
    
    # Get all user dashboards for this department
    user_dashboards = Dashboard.query.filter_by(
        department_id=department_id,
        page_target='user'
    ).all()
    
    # Create a mapping of user_id to dashboard for quick lookups
    dashboard_by_user = {dashboard.target_user_id: dashboard for dashboard in user_dashboards}
    
    # Prepare user data for template
    for user in users:
        # Check if user has a dashboard
        user.has_dashboard = user.id in dashboard_by_user
        
        # Set role for template
        if user.is_admin:
            user.role = 'admin'
        elif user.is_supervisor:
            user.role = 'supervisor'
        else:
            user.role = 'user'
    
    return render_template('department_user_dashboards.html', 
                          department=department,
                          users=users,
                          user_dashboards=user_dashboards)

@app.route('/admin/user-dashboards')
@login_required
def admin_all_user_dashboards():
    """Admin view of all user dashboards across all departments"""
    # Check if user is admin
    if not current_user.is_admin:
        flash('Only admins can access this area', 'danger')
        return redirect(url_for('index'))
    
    # Get all user dashboards grouped by department
    departments = Department.query.all()
    department_dashboards = {}
    
    for dept in departments:
        dashboards = Dashboard.query.filter_by(
            department_id=dept.id,
            page_target='user'
        ).all()
        
        if dashboards:
            department_dashboards[dept] = dashboards
    
    return render_template('admin/all_user_dashboards.html', 
                          department_dashboards=department_dashboards)

@app.route('/reset_password', methods=['GET', 'POST'])
@login_required
def reset_password():
    """Reset password page for first-time login or when reset is required"""
    # Only allow access if the user needs to reset their password
    if not current_user.need_password_reset:
        return redirect(url_for('index'))
    
    class PasswordResetForm(FlaskForm):
        password = PasswordField('New Password', validators=[DataRequired(), Length(min=6)])
        confirm_password = PasswordField('Confirm New Password', validators=[DataRequired(), EqualTo('password')])
        submit = SubmitField('Reset Password')
    
    form = PasswordResetForm()
    
    if form.validate_on_submit():
        current_user.set_password(form.password.data)
        current_user.need_password_reset = False
        db.session.commit()
        flash('Your password has been updated! You can now use the application.', 'success')
        
        # Redirect to user dashboard
        return redirect(url_for('view_user_dashboard'))
    
    return render_template('reset_password.html', title='Reset Password', form=form)

def get_widget_templates():
    """
    Returns a dictionary of widget templates for the dashboard builder.
    These templates are used to create new widgets in the dashboard.
    """
    return {
        'text-block': {
            'type': 'text-block',
            'title': 'Text Block',
            'content': '<p>Enter your content here...</p>'
        },
        'image-block': {
            'type': 'image-block',
            'title': 'Image',
            'imageUrl': '',
            'altText': '',
            'height': 'auto',
            'width': '100%'
        },
        'two-column': {
            'type': 'two-column',
            'title': 'Two Column Layout',
            'leftWidth': 6,
            'leftContent': '<p>Left column content...</p>',
            'rightContent': '<p>Right column content...</p>'
        }
    }

@app.route('/dashboard_builder/<dashboard_type>/<identifier>', methods=['GET', 'POST'])
@login_required  # Add login requirement
def dashboard_builder(dashboard_type, identifier):
    """Dashboard builder route for both department and user dashboards"""
    try:
        # Validate dashboard type
        if dashboard_type not in ['department', 'user']:
            flash('Invalid dashboard type', 'danger')
            return redirect(url_for('index'))
        
        # Get department and user info
        if dashboard_type == 'department':
            department = Department.query.get_or_404(identifier)
            target_user = None
            
            # Check if user has permission to edit department dashboard
            if not (current_user.is_admin or 
                   (current_user.is_supervisor and str(current_user.department_id) == str(department.id))):
                flash('You do not have permission to edit this department dashboard', 'danger')
                return redirect(url_for('index'))
                
        else:  # user dashboard
            target_user = User.query.get_or_404(identifier)
            department = Department.query.get(target_user.department_id)
            
            # Check if user has permission to edit user dashboard
            if not (current_user.is_admin or 
                   (current_user.is_supervisor and str(current_user.department_id) == str(department.id))):
                flash('You do not have permission to edit this user dashboard', 'danger')
                return redirect(url_for('index'))
        
        # Create form instance
        form = DashboardForm()
        
        # POST request handling
        if request.method == 'POST':
            if form.validate_on_submit():
                try:
                    # Get dashboard data from form
                    dashboard_data = json.loads(form.dashboard_json.data)
                    
                    # Create or update dashboard
                    dashboard = Dashboard.query.filter_by(
                        department_id=department.id if dashboard_type == 'department' else target_user.department_id,
                        page_target=dashboard_type,
                        target_user_id=target_user.id if dashboard_type == 'user' else None
                    ).first()
                    
                    if not dashboard:
                        dashboard = Dashboard(
                            department_id=department.id if dashboard_type == 'department' else target_user.department_id,
                            page_target=dashboard_type,
                            target_user_id=target_user.id if dashboard_type == 'user' else None,
                            title=dashboard_data.get('title', 'Untitled Dashboard'),
                            description=dashboard_data.get('description', '')
                        )
                        db.session.add(dashboard)
                    
                    # Save dashboard data to file
                    content_dir = dashboard.get_content_dir()
                    os.makedirs(content_dir, exist_ok=True)
                    
                    json_path = os.path.join(content_dir, 'dashboard.json')
                    with open(json_path, 'w', encoding='utf-8') as f:
                        json.dump(dashboard_data, f, indent=2)
                    
                    db.session.commit()
                    flash('Dashboard saved successfully', 'success')
                    return redirect(url_for('index'))
                    
                except Exception as e:
                    db.session.rollback()
                    app.logger.error(f"Error saving dashboard: {str(e)}")
                    flash(f'An error occurred while saving the dashboard: {str(e)}', 'danger')
        
        # GET request handling
        dashboard = None
        dashboard_data = None
        
        # Try to load dashboard data from request args first
        if request.args.get('dashboard_id'):
            dashboard = Dashboard.query.get_or_404(request.args.get('dashboard_id'))
        else:
            # If no dashboard_id in args, try to find existing dashboard for department/user
            if dashboard_type == 'department':
                dashboard = Dashboard.query.filter_by(
                    department_id=identifier,
                    page_target='department'
                ).first()
            else:  # user dashboard
                dashboard = Dashboard.query.filter_by(
                    department_id=target_user.department_id,
                    page_target='user',
                    target_user_id=target_user.id
                ).first()
        
        if dashboard:
            if dashboard_type == 'department':
                # Use the new method for department dashboards
                dashboard_data = dashboard.get_department_dashboard_content()
                if not dashboard_data:
                    dashboard_data = {'title': dashboard.title, 'description': dashboard.description, 'widgets': []}
            else:
                # Use the new method for user dashboards
                dashboard_data = dashboard.get_user_dashboard_content()
                if not dashboard_data:
                    dashboard_data = {'title': dashboard.title, 'description': dashboard.description, 'widgets': []}
        else:
            # No existing dashboard found, create new one
            dashboard_data = {'title': 'Untitled Dashboard', 'description': '', 'widgets': []}

        return render_template('dashboard_builder.html', 
                             form=form,
                             dashboard_type=dashboard_type,
                             department=department,
                             target_user=target_user if dashboard_type == 'user' else None,
                             dashboard=dashboard,
                             dashboard_data=dashboard_data)

    except Exception as e:
        flash(f'An unexpected error occurred: {str(e)}', 'danger')
        return redirect(url_for('index'))

@app.route('/plotly-chart/<path:filepath>')
def serve_plotly_chart(filepath):
    """
    Extract Plotly chart data from a local HTML file and serve it as JavaScript.
    This approach directly injects the Plotly chart into the page when loaded,
    avoiding iframe security restrictions completely.
    
    Usage: <script src="/plotly-chart/C:/Path/To/File.html"></script>
    """
    try:
        # Decode the URL-encoded filepath
        import urllib.parse
        decoded_path = urllib.parse.unquote(filepath)
        
        # Normalize the file path
        file_path = os.path.normpath(decoded_path)
        
        # Check if file exists
        if not os.path.isfile(file_path):
            return f"console.error('Error: File not found: {file_path}');", 404, {'Content-Type': 'application/javascript'}
        
        # Read the HTML file content
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Extract Plotly data using regex
        import re
        
        # Try different patterns to extract Plotly data
        # First pattern: Look for the Plotly.newPlot call directly
        match = re.search(r'Plotly\.newPlot\([\'"]([^\'"]*)[\'"]\s*,\s*(\[.*?\])\s*,\s*({.*?})', content, re.DOTALL)
        
        if not match:
            # Second pattern: Try to find data and layout defined as variables
            data_match = re.search(r'var\s+data\s*=\s*(\[.*?\]);', content, re.DOTALL)
            layout_match = re.search(r'var\s+layout\s*=\s*({.*?});', content, re.DOTALL)
            
            if data_match and layout_match:
                # Use default div ID since we couldn't extract it
                div_id = "plotly-chart-" + str(hash(file_path) % 10000)
                data = data_match.group(1)
                layout = layout_match.group(1)
            else:
                # Third pattern: Try alternate pattern for older Plotly versions
                match = re.search(r'data\s*=\s*(\[.*?\]).*?layout\s*=\s*({.*?})', content, re.DOTALL)
                if match:
                    # Use default div ID since we couldn't extract it
                    div_id = "plotly-chart-" + str(hash(file_path) % 10000)
                    data = match.group(1)
                    layout = match.group(2)
                else:
                    # Fourth pattern: Look for JSON data in a script tag
                    json_match = re.search(r'<script[^>]*>\s*var\s+([^\s=]+)\s*=\s*(\{.*?"data".*?\});?\s*</script>', content, re.DOTALL)
                    if json_match:
                        # This is likely a JSON object containing both data and layout
                        json_var = json_match.group(1)
                        json_data = json_match.group(2)
                        
                        # Use default div ID
                        div_id = "plotly-chart-" + str(hash(file_path) % 10000)
                        
                        # Create specialized JavaScript for this case
                        js_content = f"""
                        // Plotly chart extracted from {file_path}
                        (function() {{
                            // Create a unique div ID to avoid conflicts
                            var chartId = '{div_id}';
                            
                            // Create div if it doesn't exist
                            if (!document.getElementById(chartId)) {{
                                var targetElement = document.currentScript;
                                var div = document.createElement('div');
                                div.id = chartId;
                                div.style.width = '100%';
                                div.style.height = '100%';
                                targetElement.parentNode.insertBefore(div, targetElement.nextSibling);
                            }}
                            
                            // Parse the JSON data
                            var {json_var} = {json_data};
                            
                            // Extract data and layout
                            var data = {json_var}.data || [];
                            var layout = {json_var}.layout || {{}};
                            
                            // Add responsive config
                            var config = {{
                                responsive: true,
                                displayModeBar: true,
                                displaylogo: false
                            }};
                            
                            // Render the chart
                            Plotly.newPlot(chartId, data, layout, config);
                        }})();
                        """
                        
                        # Return the JavaScript with proper content type
                        return js_content, 200, {'Content-Type': 'application/javascript'}
                    else:
                        # Final attempt: Try to find any HTML div with a Plotly plot
                        div_match = re.search(r'<div\s+id=[\'"]([^\'"]+)[\'"][^>]*>.*?</div>', content, re.DOTALL)
                        if div_match:
                            div_id = div_match.group(1)
                            
                            # Just extract the entire HTML and rely on plotly.js to handle it
                            js_content = f"""
                            // Plotly chart extracted from {file_path}
                            (function() {{
                                // Create a unique div ID to avoid conflicts
                                var chartId = '{div_id}-embedded';
                                
                                // Create div if it doesn't exist
                                if (!document.getElementById(chartId)) {{
                                    var targetElement = document.currentScript;
                                    var div = document.createElement('div');
                                    div.id = chartId;
                                    div.style.width = '100%';
                                    div.style.height = '100%';
                                    targetElement.parentNode.insertBefore(div, targetElement.nextSibling);
                                    
                                    // Create an attempt to re-render based on the HTML
                                    setTimeout(function() {{
                                        if (window.{div_id} && window.{div_id}.data && window.{div_id}.layout) {{
                                            Plotly.newPlot(chartId, window.{div_id}.data, window.{div_id}.layout, {{
                                                responsive: true,
                                                displayModeBar: true,
                                                displaylogo: false
                                            }});
                                        }} else {{
                                            div.innerHTML = '<div class="alert alert-warning">Unable to extract chart data directly. Try using the iframe method instead.</div>';
                                        }}
                                    }}, 100);
                                }}
                            }})();
                            """
                            
                            # Return the JavaScript with proper content type
                            return js_content, 200, {'Content-Type': 'application/javascript'}
                        else:
                            return f"console.error('Error: Could not extract Plotly data from {file_path}');", 400, {'Content-Type': 'application/javascript'}
        else:
            div_id = match.group(1)
            data = match.group(2)
            layout = match.group(3)
        
        # Generate JavaScript that will create a div and render the chart when loaded
        js_content = f"""
        // Plotly chart extracted from {file_path}
        (function() {{
            // Create a unique div ID to avoid conflicts
            var chartId = '{div_id}';
            
            // Create div if it doesn't exist
            if (!document.getElementById(chartId)) {{
                var targetElement = document.currentScript;
                var div = document.createElement('div');
                div.id = chartId;
                div.style.width = '100%';
                div.style.height = '100%';
                targetElement.parentNode.insertBefore(div, targetElement.nextSibling);
                console.log('Created Plotly div with ID:', chartId);
            }}
            
            // Load the chart data
            var data = {data};
            var layout = {layout};
            
            // Add responsive config
            var config = {{
                responsive: true,
                displayModeBar: true,
                displaylogo: false
            }};
            
            // Render the chart with a slight delay to ensure DOM is ready
            setTimeout(function() {{
                console.log('Rendering Plotly chart with data:', data);
                Plotly.newPlot(chartId, data, layout, config);
            }}, 100);
        }})();
        """
        
        # Return the JavaScript with proper content type
        return js_content, 200, {'Content-Type': 'application/javascript'}
    
    except Exception as e:
        app.logger.error(f"Error serving Plotly chart: {str(e)}")
        error_js = f"console.error('Error loading Plotly chart: {str(e)}');"
        return error_js, 500, {'Content-Type': 'application/javascript'}

@app.route('/browse-files', methods=['GET'])
def browse_files():
    """
    Browse directories and list files for the file browser feature.
    Returns directory contents in JSON format.
    
    Query parameters:
    - path: The directory path to list (default is user's home directory)
    - filter: File extension filter (e.g., '.html')
    """
    import os
    from pathlib import Path
    
    # Get the path to browse (default to user's home directory)
    path = request.args.get('path')
    if not path:
        # Use Path.home() to get the user's home directory
        home_dir = str(Path.home())
        app.logger.info(f"No path specified, using home directory: {home_dir}")
        path = home_dir
    
    # Get file extension filter
    file_filter = request.args.get('filter', '.html').lower()
    
    try:
        # Normalize the path
        path = os.path.normpath(path)
        
        app.logger.info(f"Browsing directory: {path}")
        
        # Special handling for root directory (list drives on Windows)
        if path in ["C:", "C:\\", "/"]:
            # On Windows, list all available drives
            if os.name == 'nt':
                import string
                
                # Get logical drives
                items = []
                bitmask = ctypes.windll.kernel32.GetLogicalDrives()
                for letter in string.ascii_uppercase:
                    if bitmask & 1:
                        drive = f"{letter}:"
                        drive_path = f"{drive}\\"
                        try:
                            # Check if drive is accessible
                            os.listdir(drive_path)
                            items.append({
                                "name": drive,
                                "path": drive_path,
                                "type": "drive",
                                "isDir": True,
                                "size": ""
                            })
                        except:
                            # Skip inaccessible drives
                            pass
                    bitmask >>= 1
                
                # Sort drives alphabetically
                items.sort(key=lambda x: x["name"])
                
                return jsonify({
                    "current_path": "C:\\",
                    "parent_path": None,
                    "items": items
                })
        
        # Check if path exists
        if not os.path.exists(path):
            return jsonify({"error": f"Path does not exist: {path}"}), 404
        
        # Get parent directory
        parent_dir = os.path.dirname(path)
        
        # Handle case when path is a root drive (e.g., "C:\")
        if os.path.splitdrive(path)[1] in ['\\', '/']:
            parent_dir = None
        
        # Get directory contents
        if os.path.isdir(path):
            items = []
            
            try:
                # List directory contents
                for item in os.listdir(path):
                    try:
                        item_path = os.path.join(path, item)
                        is_dir = os.path.isdir(item_path)
                        
                        # Skip hidden files on Windows (files starting with .)
                        if item.startswith('.') and os.name == 'nt':
                            continue
                        
                        # Skip non-matching files if filter is specified
                        if not is_dir and file_filter and not item.lower().endswith(file_filter):
                            continue
                        
                        # Add item to list
                        items.append({
                            "name": item,
                            "path": item_path,
                            "type": "dir" if is_dir else "file",
                            "isDir": is_dir,
                            "size": "" if is_dir else os.path.getsize(item_path)
                        })
                    except (PermissionError, OSError) as e:
                        # Skip files/folders we can't access
                        app.logger.warning(f"Failed to access {item} in {path}: {e}")
                        continue
            except PermissionError:
                return jsonify({"error": f"Permission denied accessing: {path}"}), 403
            
            # Sort items: directories first, then files
            items.sort(key=lambda x: (0 if x["isDir"] else 1, x["name"].lower()))
            
            return jsonify({
                "current_path": path,
                "parent_path": parent_dir,
                "items": items
            })
        else:
            # If it's a file, return file info
            return jsonify({
                "current_path": path,
                "parent_path": parent_dir,
                "file_info": {
                    "name": os.path.basename(path),
                    "path": path,
                    "size": os.path.getsize(path),
                    "type": "file"
                }
            })
    
    except Exception as e:
        app.logger.error(f"Error browsing files: {str(e)}")
        return jsonify({"error": f"Error browsing files: {str(e)}"}), 500

@app.route('/plotly-chart-iframe/<path:filepath>')
def serve_plotly_chart_iframe(filepath):
    """
    Ultra-simple file serving - just read the HTML file and return it.
    This is the most direct and reliable approach, similar to how PlotSharingTool.py works.
    
    Usage: <iframe src="/plotly-chart-iframe/C:/Path/To/File.html"></iframe>
    """
    try:
        # Decode the URL-encoded filepath
        import urllib.parse
        decoded_path = urllib.parse.unquote(filepath)
        
        # Normalize the file path
        file_path = os.path.normpath(decoded_path)
        
        app.logger.info(f"Simple file serving: {file_path}")
        
        # Check if file exists
        if not os.path.isfile(file_path):
            app.logger.error(f"File not found: {file_path}")
            return f"""
            <html>
                <body>
                    <div style='color:red; font-family:Arial; padding:20px; text-align:center;'>
                        <h3>Error: File not found</h3>
                        <p>{file_path}</p>
                        <p>Please check the file path and try again.</p>
                    </div>
                </body>
            </html>
            """, 404
        
        # Simple extension check - no complex MIME type handling
        if not file_path.lower().endswith('.html'):
            app.logger.error(f"Not an HTML file: {file_path}")
            return f"""
            <html>
                <body>
                    <div style='color:red; font-family:Arial; padding:20px; text-align:center;'>
                        <h3>Error: Only HTML files are supported</h3>
                        <p>The file must have a .html extension</p>
                    </div>
                </body>
            </html>
            """, 400
        
        # Read the file directly - no manipulation
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Set headers to allow embedding in an iframe from any origin
        response = app.make_response(content)
        response.headers['X-Frame-Options'] = 'ALLOWALL'
        response.headers['Content-Security-Policy'] = "frame-ancestors *"
        
        # Return the file content directly
        return response
    
    except Exception as e:
        app.logger.error(f"Error serving file: {str(e)}")
        return f"""
        <html>
            <body>
                <div style='color:red; font-family:Arial; padding:20px; text-align:center;'>
                    <h3>Error serving file</h3>
                    <p>{str(e)}</p>
                </div>
            </body>
        </html>
        """, 500

# Add this function after get_widget_templates
def render_dashboard_widgets(dashboard_data):
    """
    Render dashboard widgets from JSON data to HTML.
    This is used when saving/displaying the dashboard.
    """
    html = ''
    
    try:
        if not isinstance(dashboard_data, dict) or 'widgets' not in dashboard_data:
            app.logger.error("Invalid dashboard data format: %s", str(dashboard_data)[:100])
            return '<div class="alert alert-danger">Invalid dashboard data format</div>'
        
        widgets = dashboard_data.get('widgets', [])
        for widget in widgets:
            widget_type = widget.get('type')
            widget_id = widget.get('id', f'widget-{uuid.uuid4()}')
            
            # Start widget container
            html += f'<div class="widget-container" id="{widget_id}">'
            
            if widget_type == 'text-block':
                title = widget.get('title', '')
                content = widget.get('content', '')
                html += f'<h3>{title}</h3>'
                html += f'<div>{content}</div>'
                
            elif widget_type == 'image-block':
                title = widget.get('title', 'Image')
                image_url = widget.get('imageUrl', '')
                alt_text = widget.get('altText', '')
                height = widget.get('height', 'auto')
                width = widget.get('width', '100%')
                
                html += f'<h3>{title}</h3>'
                html += f'<img src="{image_url}" alt="{alt_text}" style="height: {height}; width: {width};">'
            
            elif widget_type == 'two-column':
                left_col_width = widget.get('leftColWidth', '6')
                right_col_width = widget.get('rightColWidth', '6')
                
                html += f'''
                <div class="row">
                    <div class="col-md-{left_col_width}" id="left-col-{widget_id}">
                '''
                
                # Render left column widgets
                left_col_widgets = widget.get('leftCol', [])
                for left_widget in left_col_widgets:
                    # Recursively render nested widgets
                    nested_data = {'widgets': [left_widget]}
                    html += render_dashboard_widgets(nested_data)
                
                if not left_col_widgets:
                    html += '<div class="placeholder-widget p-3 border border-dashed"><p class="text-center text-muted">Left Column Content</p></div>'
                
                html += f'''
                    </div>
                    <div class="col-md-{right_col_width}" id="right-col-{widget_id}">
                '''
                
                # Render right column widgets
                right_col_widgets = widget.get('rightCol', [])
                for right_widget in right_col_widgets:
                    # Recursively render nested widgets
                    nested_data = {'widgets': [right_widget]}
                    html += render_dashboard_widgets(nested_data)
                
                if not right_col_widgets:
                    html += '<div class="placeholder-widget p-3 border border-dashed"><p class="text-center text-muted">Right Column Content</p></div>'
                
                html += '''
                    </div>
                </div>
                '''
            
            else:
                html += f'<div class="alert alert-warning">Unknown widget type: {widget_type}</div>'
            
            # End widget container
            html += '</div>'
        
        return html
    except Exception as e:
        app.logger.error(f"Error rendering dashboard widgets: {str(e)}")
        return f'<div class="alert alert-danger">Error rendering dashboard: {str(e)}</div>'

# Keep the first implementation at line 2659, but make it handle both URL patterns
@app.route('/api/google-sheets-webhook', methods=['POST'])
@app.route('/api/google-sheets/webhook', methods=['POST'])  # Add this alternative URL pattern
def google_sheets_webhook():
    """
    Webhook endpoint for receiving data from Google Sheets via Apps Script
    This endpoint receives spreadsheet data and stores it for dashboard charts
    """
    try:
        # Get request data
        data = request.json
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
            
        # Validate required fields
        required_fields = ['chart_id', 'webhook_key', 'headers', 'data']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing required field: {field}'}), 400
        
        # Security check - validate webhook key (in production, use a proper secure key)
        webhook_key = data.get('webhook_key')
        if webhook_key != 'your-secret-key':  # In production, use app.config or environment variable
            return jsonify({'success': False, 'error': 'Invalid webhook key'}), 403
            
        # Extract chart data
        chart_id = data.get('chart_id')
        sheet_name = data.get('sheet_name', 'Unknown Sheet')
        spreadsheet_name = data.get('spreadsheet_name', 'Unknown Spreadsheet')
        spreadsheet_url = data.get('spreadsheet_url', '')
        headers = data.get('headers', [])
        chart_data = data.get('data', [])
        
        # Create a unique folder path for this chart's data
        chart_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'google_sheets_data', chart_id)
        os.makedirs(chart_dir, exist_ok=True)
        
        # Save the data to a JSON file
        data_file = os.path.join(chart_dir, 'data.json')
        
        # Add timestamp for tracking when data was last updated
        data['last_updated'] = datetime.now(UTC).isoformat()
        
        with open(data_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
            
        app.logger.info(f"Received Google Sheets data for chart ID '{chart_id}', saved to {data_file}")
        
        # Return success response
        return jsonify({
            'success': True, 
            'message': 'Data received and processed successfully',
            'chart_id': chart_id,
            'rows_processed': len(chart_data)
        })
        
    except Exception as e:
        app.logger.error(f"Error processing Google Sheets webhook: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

# Add route to retrieve Google Sheets data for charts
@app.route('/api/google-sheets-data/<chart_id>', methods=['GET'])
def get_google_sheets_data(chart_id):
    """
    Retrieve saved Google Sheets data for a specific chart ID
    This endpoint is called by the dashboard to render Google Sheets charts
    """
    try:
        app.logger.info(f"Received request for Google Sheets data with chart_id: {chart_id}")
        
        # Sanitize chart_id to prevent directory traversal
        if '..' in chart_id or '/' in chart_id:
            app.logger.warning(f"Invalid chart ID format: {chart_id}")
            return jsonify({'success': False, 'error': 'Invalid chart ID format'}), 400
            
        # Create the path to the data file
        data_file = os.path.join(app.config['UPLOAD_FOLDER'], 'google_sheets_data', chart_id, 'data.json')
        app.logger.info(f"Looking for data file at: {data_file}")
        
        # Check if the file exists
        if not os.path.exists(data_file):
            app.logger.warning(f"Data file not found for chart ID '{chart_id}' at {data_file}")
            
            # FOR DEMO/DEVELOPMENT ONLY: Check if we have the sample CSV data to use as a fallback
            csv_file = os.path.join(app.root_path, 'static', 'sample_data', 'Metrology Indirect Hours - FY2025.csv')
            if os.path.exists(csv_file):
                app.logger.info(f"Using sample CSV data from {csv_file} as fallback")
                
                # Generate sample data from the CSV
                import csv
                try:
                    with open(csv_file, 'r', encoding='utf-8') as f:
                        csv_reader = csv.reader(f)
                        rows = list(csv_reader)
                        
                    # Process the CSV data based on the updated format
                    data_label = None
                    month_headers = []
                    employee_data = []
                    
                    # Find data label row (row with "Indirect Hours" or "Ops Completed")
                    for i, row in enumerate(rows):
                        if len(row) > 1 and (("Indirect Hours" in row) or ("Ops Completed" in row)):
                            data_label = next((cell for cell in row if cell and cell != ","), "")
                            
                            # The next row should contain the month headers
                            if i + 1 < len(rows) and rows[i+1][0].lower() == "employee":
                                # Get month headers from the row after the data label
                                month_headers = [cell for j, cell in enumerate(rows[i+1]) if j > 0 and cell]
                                
                                # Now get the employee data rows
                                employee_start_row = i + 2  # Start from the row after headers
                                
                                # Process employee data until we hit "Total" or empty row
                                for j in range(employee_start_row, len(rows)):
                                    if not rows[j][0] or rows[j][0].lower() in ["total", "average"]:
                                        break
                                        
                                    # Create an employee data object
                                    emp_obj = {"Employee": rows[j][0]}
                                    
                                    # Add month values - keep original month names as keys
                                    for k, month in enumerate(month_headers):
                                        if k + 1 < len(rows[j]):
                                            # Try to convert to float if it's a number
                                            try:
                                                value = float(rows[j][k+1]) if rows[j][k+1] else ""
                                            except ValueError:
                                                value = rows[j][k+1]
                                            emp_obj[month] = value
                                            
                                    employee_data.append(emp_obj)
                                    
                                break
                        
                    if not month_headers or not employee_data:
                        raise ValueError("Could not find valid data in CSV file")
                        
                    # CRITICAL: Use the EXACT chart_id from the request without any modification
                    sample_data = {
                        "chart_id": chart_id,  # Use the exact chart_id that was requested
                        "webhook_key": "sample-data",
                        "sheet_name": "Metrology",
                        "table_name": data_label or "Metrology Data",
                        "spreadsheet_name": "Metrology Data",
                        "spreadsheet_url": "",
                        "description": "Sample Metrology Data (auto-generated)",
                        "last_updated": datetime.utcnow().isoformat(),
                        "headers": ["Employee"] + month_headers,
                        "data": employee_data,
                        "data_label": data_label
                    }
                    
                    # Ensure the directory exists
                    os.makedirs(os.path.dirname(data_file), exist_ok=True)
                    
                    # Save this data for future use with the exact chart_id
                    with open(data_file, 'w', encoding='utf-8') as f:
                        json.dump(sample_data, f, indent=2)
                        
                    app.logger.info(f"Successfully created sample data file at {data_file} with chart_id={chart_id}")
                    return jsonify({'success': True, 'data': sample_data})
                except Exception as csv_error:
                    app.logger.error(f"Error creating sample data: {str(csv_error)}")
            
            # If we couldn't use fallback data
            return jsonify({
                'success': False, 
                'error': f'No data found for chart ID: {chart_id}. Please ensure data has been sent from Google Sheets.'
            }), 404
            
        # Read the data file
        with open(data_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            app.logger.info(f"Successfully loaded data for chart ID '{chart_id}'")
            
        # CRITICAL: Always ensure the chart_id in the returned data matches the requested chart_id
        if data.get('chart_id') != chart_id:
            app.logger.warning(f"Chart ID mismatch: requested={chart_id}, found={data.get('chart_id')}. Fixing...")
            data['chart_id'] = chart_id
            
            # Save the corrected data for future use
            with open(data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
        return jsonify({'success': True, 'data': data})
        
    except Exception as e:
        app.logger.error(f"Error retrieving Google Sheets data: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

# Route to access the Metrology chart guide
@app.route('/metrology-chart-guide')
def metrology_chart_guide():
    """
    Displays a guide for setting up Metrology charts with Google Sheets
    This helps users understand how to properly configure their charts
    """
    guide_path = os.path.join(app.root_path, 'static', 'dashboards', 'metrology_chart_guide.html')
    
    if os.path.exists(guide_path):
        with open(guide_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return content
    else:
        return redirect(url_for('index'))

# File browser API endpoint for Plotly charts
@app.route('/api/file-browser')
@login_required
def file_browser():
    """API endpoint to browse files and directories for Plotly charts"""
    path = request.args.get('path', '')
    
    # For security, restrict browsing to allowed directories
    base_dir = app.config['UPLOAD_FOLDER']
    
    # Create the plotly directory in uploads if it doesn't exist
    plotly_dir = os.path.join(base_dir, 'plotly')
    if not os.path.exists(plotly_dir):
        app.logger.info(f"Creating plotly directory at {plotly_dir}")
        os.makedirs(plotly_dir, exist_ok=True)
    
    # Handle special case for user profile directory
    if path.startswith('/userprofile'):
        # Get the user's home directory
        user_profile = os.path.expanduser('~')
        
        # Extract the relative path after /userprofile
        rel_path = path.replace('/userprofile', '', 1)
        target_path = os.path.normpath(os.path.join(user_profile, rel_path.lstrip('/')))
        
        # Ensure we only browse within the user profile directory for security
        if not os.path.commonpath([target_path, user_profile]) == user_profile:
            return jsonify({'error': 'Access to this path is not allowed for security reasons'}), 403
    # Handle network drive or absolute paths
    elif re.match(r'^[a-zA-Z]:[/\\]', path):
        # Direct access to a drive (e.g., O:/Metrology Database Plots)
        app.logger.info(f"Accessing network drive path: {path}")
        target_path = os.path.normpath(path)
        
        # Optional: Add security checks if needed
        # For example, restrict to specific allowed drives or paths
        allowed_paths = [
            'O:/',
            'O:\\',
            'O:/Metrology Database Plots',
            'O:\\Metrology Database Plots',
            # Add other allowed paths here
        ]
        
        # Check if this path is allowed
        allowed = False
        for allowed_path in allowed_paths:
            norm_allowed_path = os.path.normpath(allowed_path)
            if target_path.startswith(norm_allowed_path):
                allowed = True
                break
                
        if not allowed:
            app.logger.warning(f"Access to path not allowed: {target_path}")
            return jsonify({'error': 'Access to this network path is not allowed for security reasons'}), 403
    # Handle paths that start with '/uploads'
    elif path.startswith('/uploads'):
        path = path.replace('/uploads', '', 1)
        # Ensure path stays within uploads directory
        target_path = os.path.normpath(os.path.join(base_dir, path.lstrip('/')))
        if not os.path.commonpath([target_path, base_dir]) == base_dir:
            return jsonify({'error': 'Access to this path is not allowed for security reasons'}), 403
        
        # Create the plotly directory if it doesn't exist
        plotly_dir = os.path.join(base_dir, 'plotly')
        if not os.path.exists(plotly_dir):
            os.makedirs(plotly_dir, exist_ok=True)
    else:
        # Default to uploads directory
        target_path = os.path.normpath(os.path.join(base_dir, path.lstrip('/')))
        if not os.path.commonpath([target_path, base_dir]) == base_dir:
            return jsonify({'error': 'Access to this path is not allowed for security reasons'}), 403
    
    if not os.path.exists(target_path):
        return jsonify({'error': 'Path does not exist'}), 404
    
    if not os.path.isdir(target_path):
        return jsonify({'error': 'Path is not a directory'}), 400
    
    # Combined files array to store both directories and files
    files = []
    
    try:
        for item in os.listdir(target_path):
            item_path = os.path.join(target_path, item)
            is_dir = os.path.isdir(item_path)
            
            # Use forward slashes for consistency
            item_full_path = os.path.join(path, item).replace('\\', '/')
            
            files.append({
                'name': item,
                'is_dir': is_dir,
                'size': 0 if is_dir else os.path.getsize(item_path),
                'path': item_full_path
            })
    except Exception as e:
        app.logger.error(f"Error listing directory {target_path}: {str(e)}")
        return jsonify({'error': f'Error listing directory: {str(e)}'}), 500
    
    return jsonify({
        'current_path': path,
        'files': files
    })

@app.route('/plotly-chart-iframe/<path:file_path>')
@login_required
def plotly_chart_iframe(file_path):
    """Serve a Plotly chart HTML file in an iframe"""
    # Log the original file path for debugging
    app.logger.info(f"Original file path: {file_path}")
    
    # First, decode the file path - this handles standard URL encoding
    # This may be encoded once or twice depending on the client
    try:
        # Handle double encoding (JavaScript encodeURIComponent creates %2520 for spaces)
        if '%25' in file_path:
            app.logger.info(f"Detected double-encoded URL: {file_path}")
            # First pass decode to convert %25 to %, turning %2520 into %20
            file_path = urllib.parse.unquote(file_path)
            app.logger.info(f"First decode pass: {file_path}")
            
        # Now do a regular decode (handles single encoding or second pass of double encoding)
        file_path = urllib.parse.unquote(file_path)
        app.logger.info(f"Decoded file path: {file_path}")
    except Exception as e:
        app.logger.error(f"Error decoding URL: {str(e)}")
    
    # Check if this is a direct file path (starts with C:/ or other drive letter)
    is_direct_path = False
    if re.match(r'^[a-zA-Z]:[/\\]', file_path):
        is_direct_path = True
        app.logger.info(f"Detected direct file path: {file_path}")
        target_path = file_path
    
    # Handle userprofile paths
    elif 'userprofile' in file_path.lower():
        user_home = os.path.expanduser('~')
        app.logger.info(f"User home directory: {user_home}")
        
        # Keep original file_path for logging
        original_path = file_path
        
        # Normalize the path formatting - remove leading slash if present
        if file_path.startswith('/'):
            file_path = file_path[1:]
            
        # Do case-insensitive comparison but keep original case for the path
        file_path_lower = file_path.lower()
        
        # Split the path at userprofile to get the relative path
        if file_path_lower.startswith('userprofile/'):
            # Find the actual index where userprofile/ ends to preserve original case
            idx = len('userprofile/')
            rel_path = file_path[idx:]
        elif '/userprofile/' in file_path_lower:
            # Find the position where /userprofile/ appears
            idx = file_path_lower.find('/userprofile/')
            rel_path = file_path[idx + len('/userprofile/'):]
        else:
            # Handle other possible formats
            # First, locate 'userprofile' in the lowercase version
            idx = file_path_lower.find('userprofile')
            if idx >= 0:
                # Use the same index to get original case version
                rel_path = file_path[idx + len('userprofile'):].lstrip('/')
            else:
                # Fallback - should never happen if we correctly detected 'userprofile'
                rel_path = file_path
        
        # Ensure we have a valid relative path
        rel_path = rel_path.lstrip('/')
            
        # Build the target path
        target_path = os.path.normpath(os.path.join(user_home, rel_path))
        app.logger.info(f"Original path: {original_path}")
        app.logger.info(f"Relative path: {rel_path}")
        app.logger.info(f"Resolved userprofile path to: {target_path}")
    else:
        # For non-userprofile paths, see if it's relative to configured base dir
        base_dir = app.config.get('UPLOAD_FOLDER', os.path.expanduser('~'))
        
        # Handle different path prefixes
        if file_path.startswith('uploads'):
            # Default to uploads directory
            rel_path = file_path.replace('uploads', '', 1).lstrip('/')
            target_path = os.path.normpath(os.path.join(base_dir, rel_path))
            
            # Security check
            if not os.path.commonpath([target_path, base_dir]) == base_dir:
                return "Access to this file is not allowed for security reasons", 403
        else:
            # Try to see if this is a path relative to the metrology plots directory
            plots_dir = os.environ.get('METROLOGY_PLOTS_DIR')
            if plots_dir and os.path.exists(plots_dir):
                # Check if the path might be relative to the plots directory
                potential_path = os.path.normpath(os.path.join(plots_dir, file_path))
                if os.path.exists(potential_path):
                    target_path = potential_path
                    app.logger.info(f"Found file relative to plots directory: {target_path}")
                else:
                    # Last resort: assume it's a full path or a path relative to the working directory
                    target_path = os.path.normpath(file_path)
            else:
                # If no special prefix, assume it's a full path
                target_path = os.path.normpath(file_path)
                
    # Security check for non-direct paths - make sure path is within user's home directory
    if not is_direct_path:
        user_home = os.path.expanduser('~')
        try:
            real_user_home = os.path.realpath(user_home)
            real_target_path = os.path.realpath(target_path)
            
            if not real_target_path.startswith(real_user_home):
                app.logger.warning(f"Path outside user home (but might be valid): {target_path}")
                # Note: We're not blocking non-home paths here since they might be valid paths
        except ValueError as e:
            app.logger.error(f"Path error: {e}")
    
    # Check if file exists
    if not os.path.exists(target_path):
        app.logger.error(f"File not found: {target_path}")
        return f"File not found: {target_path}", 404
        
    # Check if the file is an HTML file
    if not target_path.lower().endswith('.html'):
        app.logger.error(f"Non-HTML file requested: {target_path}")
        return "Only HTML files are allowed", 403
        
    # Get protocol information for HTTPS handling
    is_https = request.headers.get('X-Forwarded-Proto') == 'https' or request.scheme == 'https'
    
    # Log what we're serving
    app.logger.info(f"Simple file serving: {target_path}")
    
    # Serve the file
    directory, filename = os.path.split(target_path)
    app.logger.info(f"Serving file from directory: {directory}, filename: {filename}")
    
    # If using HTTPS, we need to fix mixed content
    if is_https:
        try:
            import re
            with open(target_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            # Replace http: references with https: (common CDN resources)
            content = re.sub(r'http://(cdn\.plot\.ly|cdn\.jsdelivr\.net|cdnjs\.cloudflare\.com)', 
                            r'https://\1', content)
            
            # Create a custom response with the modified content
            response = app.response_class(
                response=content,
                status=200,
                mimetype='text/html'
            )
            
            app.logger.info(f"Serving modified HTML content with HTTPS fixes")
        except Exception as e:
            app.logger.error(f"Error modifying HTML content: {str(e)}")
            # Fall back to standard file serving
            response = send_from_directory(directory, filename)
    else:
        # Standard file serving
        try:
            response = send_from_directory(directory, filename)
            app.logger.info(f"Successfully served file via send_from_directory")
        except Exception as e:
            app.logger.error(f"Error serving file: {str(e)}")
            return f"Error serving file: {str(e)}", 500
    
    # Set security headers to allow embedding in iframes
    response.headers['X-Frame-Options'] = 'ALLOWALL'
    response.headers['Access-Control-Allow-Origin'] = '*'
    
    # Set Content-Security-Policy
    if is_https:
        response.headers['Content-Security-Policy'] = "frame-ancestors *; upgrade-insecure-requests"
    else:
        response.headers['Content-Security-Policy'] = "frame-ancestors *"
        
    app.logger.info(f"Successfully returning iframe response for: {target_path}")
    return response

@app.route('/test-iframe')
@login_required
def test_iframe():
    """Route for testing iframe path handling"""
    app.logger.info("Test iframe page accessed")
    return render_template('test_iframe.html')

@app.route('/test-network-path')
@login_required
def test_network_path():
    """Route for testing network path handling"""
    app.logger.info("Network path test page accessed")
    return render_template('network_path_test.html')

@app.route('/api/dashboard/<int:dashboard_id>/json')
@login_required
def api_dashboard_json(dashboard_id):
    """
    API endpoint to get the raw dashboard JSON data
    Used for debugging and recovery purposes
    """
    try:
        dashboard = Dashboard.query.get_or_404(dashboard_id)
        
        # Check access permissions
        if not is_admin(current_user) and not is_supervisor(current_user, dashboard.department_id):
            app.logger.warning(f"User {current_user.username} attempted to access dashboard {dashboard_id} without permission")
            return jsonify({
                'success': False,
                'error': 'You do not have permission to access this dashboard.'
            }), 403
        
        # Get the dashboard content
        content_dir = dashboard.get_content_dir()
        dashboard_data = None
        
        # First try dashboard.json
        json_path = os.path.join(content_dir, 'dashboard.json')
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    json_content = f.read()
                
                # Validate that it's proper JSON
                try:
                    dashboard_data = json.loads(json_content)
                    app.logger.info(f"API: Loaded dashboard content from dashboard.json file")
                    app.logger.info(f"API: Dashboard has {len(dashboard_data.get('widgets', []))} widgets")
                except json.JSONDecodeError as e:
                    app.logger.error(f"API: Invalid JSON in dashboard.json: {str(e)}")
                    # Return the raw content for client-side debugging
                    return jsonify({
                        'success': False,
                        'error': f"Invalid JSON in dashboard.json: {str(e)}",
                        'raw_content': json_content
                    }), 400
            except Exception as e:
                app.logger.error(f"API: Error reading dashboard.json: {str(e)}")
        
        # If no JSON data yet, try index.html
        if dashboard_data is None:
            index_path = os.path.join(content_dir, 'index.html')
            if os.path.exists(index_path):
                try:
                    with open(index_path, 'r', encoding='utf-8') as f:
                        html_content = f.read()
                    
                    # Look for dashboard data in the HTML
                    import re
                    json_match = re.search(r'<script[^>]*id="dashboard-data"[^>]*>(.*?)</script>', html_content, re.DOTALL)
                    if json_match:
                        try:
                            dashboard_data = json.loads(json_match.group(1).strip())
                            app.logger.info(f"API: Found dashboard data in HTML script tag")
                        except json.JSONDecodeError as e:
                            app.logger.error(f"API: Failed to parse JSON from script tag: {e}")
                            return jsonify({
                                'success': False,
                                'error': f"Failed to parse JSON from script tag: {str(e)}",
                                'raw_content': json_match.group(1).strip()
                            }), 400
                    else:
                        app.logger.error("API: Could not find dashboard data in HTML content")
                        return jsonify({
                            'success': False,
                            'error': "Could not find dashboard data in HTML content"
                        }), 404
                except Exception as e:
                    app.logger.error(f"API: Error reading index.html: {str(e)}")
        
        # If we still don't have data, return an error
        if dashboard_data is None:
            return jsonify({
                'success': False,
                'error': 'Could not find dashboard data'
            }), 404
        
        # Add dashboard metadata
        response_data = {
            'success': True,
            'dashboard_id': dashboard.id,
            'title': dashboard.title,
            'description': dashboard.description,
            'data': dashboard_data
        }
        
        return jsonify(response_data)
    
    except Exception as e:
        app.logger.error(f"API: Error getting dashboard JSON: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/supervisor/employees')
@login_required
def api_supervisor_employees():
    """API endpoint that returns employees managed by the current supervisor"""
    try:
        # Ensure user is a supervisor
        if not current_user.is_supervisor:
            return jsonify({
                'success': False,
                'error': 'You must be a supervisor to access this information'
            }), 403
            
        # Get employees for the current supervisor's department
        employees = User.query.filter_by(
            department_id=current_user.department_id
        ).all()
        
        # Get dashboards to check which employees have dashboards
        user_dashboards = Dashboard.query.filter_by(
            department_id=current_user.department_id,
            page_target='user'
        ).all()
        
        # Create a set of user IDs that have dashboards
        dashboard_user_ids = {dashboard.target_user_id for dashboard in user_dashboards}
        
        # Format employee data - exclude supervisors from the main list
        employee_data = []
        for emp in employees:
            if not emp.is_supervisor or emp.id != current_user.id:  # Include other supervisors but not self
                employee_data.append({
                    'id': emp.id,
                    'name': emp.username,  # Use username since first_name and last_name don't exist
                    'username': emp.username,
                    'title': getattr(emp, 'job_title', '') or '',  # Safely get job_title if it exists
                    'is_supervisor': emp.is_supervisor,
                    'has_dashboard': emp.id in dashboard_user_ids
                })
        
        # Sort by name
        employee_data.sort(key=lambda x: x['name'].lower())
        
        return jsonify({
            'success': True,
            'employees': employee_data
        })
        
    except Exception as e:
        app.logger.error(f"Error in api_supervisor_employees: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'An error occurred while retrieving employee data'
        }), 500

# Goals API Routes
@app.route('/api/goals')
@csrf.exempt
@login_required
def api_get_goals():
    """Get goals for current user or managed employee"""
    employee_id = request.args.get('employee_id', type=int)
    status_filter = request.args.get('status')
    category_filter = request.args.get('category')
    
    # Determine whose goals to fetch
    if employee_id:
        # Check permissions using group-wide logic (same as comments APIs)
        employee = User.query.get_or_404(employee_id)
        user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
        is_employee_viewing_own = employee_id == current_user.id
        is_manager = user_role in ['supervisor', 'group leader']
        
        # Allow access if: admin, employee viewing own goals, or manager who can manage this employee using group-wide logic
        if not current_user.is_admin and not is_employee_viewing_own:
            if not is_manager:
                return jsonify({'error': 'Not authorized to view these goals'}), 403
            
            # For managers, check group-wide access (same logic as employee loading)
            group_data = load_group_data(current_user.department_id)
            if not group_data:
                # Fallback to direct reports if no group data
                if not can_user_manage_goals_for(current_user.username, employee.username, current_user.department_id):
                    return jsonify({'error': 'Not authorized to view these goals'}), 403
            else:
                # Get all group members
                name_mapping = get_username_to_fullname_mapping(current_user.department_id)
                reverse_mapping = {v: k for k, v in name_mapping.items()}
                
                # Get all people from the hierarchy
                hierarchy = group_data.get('hierarchy', {})
                all_group_members = set(hierarchy.keys())
                
                # Also include anyone from fullTimeMembersInfo
                full_time_members = group_data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
                all_group_members.update(full_time_members)
                
                # Convert to usernames and check if employee is in the group
                managed_usernames = []
                for full_name in all_group_members:
                    username = reverse_mapping.get(full_name)
                    if username and username != current_user.username:
                        managed_usernames.append(username)
                
                # Check if the employee is in the managed group
                if employee.username not in managed_usernames:
                    return jsonify({'error': 'Not authorized to view these goals'}), 403
        goals_query = Goal.query.filter_by(employee_id=employee_id)
    else:
        # User's own goals
        goals_query = Goal.query.filter_by(employee_id=current_user.id)
    
    # Apply filters
    if status_filter:
        goals_query = goals_query.filter_by(status=status_filter)
    if category_filter:
        goals_query = goals_query.filter_by(category_id=category_filter)
    
    goals = goals_query.order_by(Goal.created_at.desc()).all()
    
    # Convert goals to dict with full names
    name_mapping = get_username_to_fullname_mapping(current_user.department_id)
    goals_data = []
    for goal in goals:
        goal_dict = goal.to_dict()
        goal_dict['employee_name'] = name_mapping.get(goal.employee.username, goal.employee.username)
        goal_dict['supervisor_name'] = name_mapping.get(goal.supervisor.username, goal.supervisor.username)
        goals_data.append(goal_dict)
    
    return jsonify(goals_data)

@app.route('/api/goals/department-overview')
@login_required
def api_get_department_goals():
    """Get all goals in the department - admin only"""
    if not current_user.is_admin:
        return jsonify({'error': 'Admin access required'}), 403
    
    # Get all goals in the specified department
    selected_department = request.args.get('department')
    if selected_department and selected_department in ['MET', 'CMP']:
        dept_list = [selected_department]
    elif current_user.department_id in ['MET', 'CMP']:
        dept_list = [current_user.department_id] 
    else:
        return jsonify({'error': 'Department must be specified'}), 400
    
    dept_user_ids = []
    for dept_id in dept_list:
        dept_users = User.query.filter_by(department_id=dept_id).all()
        dept_user_ids.extend([user.id for user in dept_users if not user.is_admin])
    
    goals_query = Goal.query.filter(Goal.employee_id.in_(dept_user_ids))
    
    # Apply filters if provided
    status_filter = request.args.get('status')
    category_filter = request.args.get('category')
    if status_filter:
        goals_query = goals_query.filter_by(status=status_filter)
    if category_filter:
        goals_query = goals_query.filter_by(category_filter)
    
    goals = goals_query.order_by(Goal.created_at.desc()).all()
    
    # Convert goals to dict with full names and role information
    goals_data = []
    
    # Get name mapping for the selected department
    dept_id = dept_list[0]  # Single department now
    name_mapping = get_username_to_fullname_mapping(dept_id)
    
    for goal in goals:
        goal_dict = goal.to_dict()
        
        # Add employee info with role (no department tags needed)
        employee_role = get_user_role_from_hierarchy(goal.employee.username, dept_id)
        role_display = f" ({employee_role})" if employee_role in ['supervisor', 'group leader'] else ""
        goal_dict['employee_name'] = name_mapping.get(goal.employee.username, goal.employee.username) + role_display
        
        # Add supervisor info with role (no department tags needed)
        supervisor_role = get_user_role_from_hierarchy(goal.supervisor.username, dept_id)
        supervisor_role_display = f" ({supervisor_role})" if supervisor_role in ['supervisor', 'group leader'] else ""
        goal_dict['supervisor_name'] = name_mapping.get(goal.supervisor.username, goal.supervisor.username) + supervisor_role_display
        
        goals_data.append(goal_dict)
    
    return jsonify(goals_data)

@app.route('/api/goals', methods=['POST'])
@csrf.exempt
@login_required
def api_create_goal():
    """Create new goal"""
    try:
        data = request.json
        app.logger.info(f"CREATE GOAL DEBUG: Received data: {data}")
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        # Check if user can create goals
        user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
        if user_role not in ['supervisor', 'group leader'] and not current_user.is_admin:
            return jsonify({'error': 'Only supervisors and group leaders can create goals'}), 403
        
        employee_id = data.get('employee_id')
        if not employee_id:
            return jsonify({'error': 'Employee ID is required'}), 400
        
        # Validate required fields
        if not data.get('title'):
            return jsonify({'error': 'Title is required'}), 400
        
        # Check if user can manage this employee
        employee = User.query.get(employee_id)
        if not employee:
            return jsonify({'error': 'Employee not found'}), 404
            
        if not current_user.is_admin and not can_user_manage_goals_for(current_user.username, employee.username, current_user.department_id):
            return jsonify({'error': 'Not authorized to create goals for this employee'}), 403
        
        # Parse due date safely
        due_date = None
        if data.get('due_date'):
            try:
                due_date = datetime.strptime(data['due_date'], '%Y-%m-%d').date()
            except ValueError:
                return jsonify({'error': 'Invalid due date format. Use YYYY-MM-DD'}), 400
        
        goal = Goal(
            title=data['title'],
            description=data.get('description', ''),
            employee_id=employee_id,
            supervisor_id=current_user.id,
            category_id=data.get('category_id'),
            due_date=due_date,
            priority=data.get('priority', 'medium'),
            status=data.get('status', 'active')
        )
        
        db.session.add(goal)
        db.session.commit()
        
        return jsonify(goal.to_dict()), 201
        
    except Exception as e:
        app.logger.error(f"Error creating goal: {str(e)}")
        app.logger.error(f"Exception type: {type(e).__name__}")
        app.logger.error(f"Request data was: {request.json}")
        import traceback
        app.logger.error(f"Full traceback: {traceback.format_exc()}")
        db.session.rollback()
        return jsonify({'error': 'Failed to create goal. Please check your input and try again.'}), 400

@app.route('/api/goals/<int:goal_id>', methods=['PUT'])
@csrf.exempt
@login_required
def api_update_goal(goal_id):
    """Update goal"""
    goal = Goal.query.get_or_404(goal_id)
    data = request.json
    
    # Check permissions
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    is_manager = user_role in ['supervisor', 'group leader']
    is_employee_viewing_own = goal.employee_id == current_user.id
    is_goal_creator = goal.supervisor_id == current_user.id
    
    # Allow updates if: admin, goal creator, or employee viewing own goal
    if not current_user.is_admin and not is_goal_creator and not is_employee_viewing_own:
        return jsonify({'error': 'Not authorized - only the goal creator can update this goal'}), 403
    
    if is_goal_creator and not is_employee_viewing_own:
        # Goal creators viewing OTHER people's goals can update everything
        updateable_fields = ['title', 'description', 'priority', 'progress_percentage', 'status']
        for field in updateable_fields:
            if field in data:
                setattr(goal, field, data[field])
        
        if 'due_date' in data and data['due_date']:
            goal.due_date = datetime.strptime(data['due_date'], '%Y-%m-%d').date()
        
        if 'supervisor_approved' in data:
            goal.supervisor_approved = data['supervisor_approved']
            if data['supervisor_approved']:
                goal.completion_date = datetime.utcnow()
    
    elif is_employee_viewing_own:
        # Anyone viewing their OWN goals (including managers) can only update progress and request completion
        
        # Allow progress updates (comment will be added separately by frontend)
        if 'progress_percentage' in data:
            goal.progress_percentage = int(data['progress_percentage'])
        
        # Allow requesting completion
        if 'employee_completed' in data:
            goal.employee_completed = data['employee_completed']
        
        # Block status and other field updates for people viewing their own goals
        restricted_fields = ['status', 'title', 'description', 'priority', 'due_date', 'supervisor_approved']
        if any(field in data for field in restricted_fields):
            return jsonify({'error': 'You can only update progress and request completion on your own goals'}), 403
    
    goal.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify(goal.to_dict())

@app.route('/api/goals/<int:goal_id>/comments', methods=['GET'])
@csrf.exempt
@login_required
def api_get_goal_comments(goal_id):
    """Get comments for a goal"""
    goal = Goal.query.get_or_404(goal_id)
    
    # Check permissions using group-wide logic
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    is_employee_viewing_own = goal.employee_id == current_user.id
    is_manager = user_role in ['supervisor', 'group leader']
    
    # Allow access if: admin, employee viewing own goal, or manager who can manage this employee using group-wide logic
    if not current_user.is_admin and not is_employee_viewing_own:
        if not is_manager:
            return jsonify({'error': 'Not authorized'}), 403
        
        # For managers, check group-wide access (same logic as main goals API)
        group_data = load_group_data(current_user.department_id)
        if not group_data:
            # Fallback to direct reports if no group data
            if not can_user_manage_goals_for(current_user.username, goal.employee.username, current_user.department_id):
                return jsonify({'error': 'Not authorized'}), 403
        else:
            # Get all group members
            name_mapping = get_username_to_fullname_mapping(current_user.department_id)
            reverse_mapping = {v: k for k, v in name_mapping.items()}
            
            # Get all people from the hierarchy
            hierarchy = group_data.get('hierarchy', {})
            all_group_members = set(hierarchy.keys())
            
            # Also include anyone from fullTimeMembersInfo
            full_time_members = group_data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
            all_group_members.update(full_time_members)
            
            # Convert to usernames and check if employee is in the group
            managed_usernames = []
            for full_name in all_group_members:
                username = reverse_mapping.get(full_name)
                if username and username != current_user.username:
                    managed_usernames.append(username)
            
            # Check if the employee is in the managed group
            if goal.employee.username not in managed_usernames:
                return jsonify({'error': 'Not authorized'}), 403
    
    comments = GoalComment.query.filter_by(goal_id=goal_id).order_by(GoalComment.created_at).all()
    name_mapping = get_username_to_fullname_mapping(current_user.department_id)
    
    return jsonify([{
        'id': comment.id,
        'comment': comment.comment,
        'user_name': name_mapping.get(comment.user.username, comment.user.username),
        'user_id': comment.user_id,
        'is_private': comment.is_private,
        'created_at': comment.created_at.isoformat()
    } for comment in comments])

@app.route('/api/goals/<int:goal_id>/comments', methods=['POST'])
@csrf.exempt
@login_required
def api_add_goal_comment(goal_id):
    """Add comment to goal"""
    goal = Goal.query.get_or_404(goal_id)
    data = request.json
    
    # Check permissions using group-wide logic
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    is_employee_viewing_own = goal.employee_id == current_user.id
    is_manager = user_role in ['supervisor', 'group leader']
    
    # Allow access if: admin, employee viewing own goal, or any manager
    if not current_user.is_admin and not is_employee_viewing_own and not is_manager:
        return jsonify({'error': 'Not authorized'}), 403
    
    comment = GoalComment(
        goal_id=goal_id,
        user_id=current_user.id,
        comment=data['comment'],
        is_private=data.get('is_private', False)
    )
    
    db.session.add(comment)
    db.session.commit()
    
    name_mapping = get_username_to_fullname_mapping(current_user.department_id)
    
    return jsonify({
        'id': comment.id,
        'comment': comment.comment,
        'user_name': name_mapping.get(current_user.username, current_user.username),
        'user_id': current_user.id,
        'is_private': comment.is_private,
        'created_at': comment.created_at.isoformat()
    }), 201

@app.route('/api/goals/<int:goal_id>/mark-viewed', methods=['POST'])
@csrf.exempt
@login_required
def api_mark_goal_viewed(goal_id):
    """Mark a goal as viewed by the current user"""
    goal = Goal.query.get_or_404(goal_id)
    
    # Check permissions using group-wide logic  
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    is_employee_viewing_own = goal.employee_id == current_user.id
    is_manager = user_role in ['supervisor', 'group leader']
    
    # Allow access if: admin, employee viewing own goal, or manager who can manage this employee using group-wide logic
    if not current_user.is_admin and not is_employee_viewing_own:
        if not is_manager:
            return jsonify({'error': 'Not authorized'}), 403
        
        # For managers, check group-wide access (same logic as main goals API)
        group_data = load_group_data(current_user.department_id)
        if not group_data:
            # Fallback to direct reports if no group data
            if not can_user_manage_goals_for(current_user.username, goal.employee.username, current_user.department_id):
                return jsonify({'error': 'Not authorized'}), 403
        else:
            # Get all group members
            name_mapping = get_username_to_fullname_mapping(current_user.department_id)
            reverse_mapping = {v: k for k, v in name_mapping.items()}
            
            # Get all people from the hierarchy
            hierarchy = group_data.get('hierarchy', {})
            all_group_members = set(hierarchy.keys())
            
            # Also include anyone from fullTimeMembersInfo
            full_time_members = group_data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
            all_group_members.update(full_time_members)
            
            # Convert to usernames and check if employee is in the group
            managed_usernames = []
            for full_name in all_group_members:
                username = reverse_mapping.get(full_name)
                if username and username != current_user.username:
                    managed_usernames.append(username)
            
            # Check if the employee is in the managed group
            if goal.employee.username not in managed_usernames:
                return jsonify({'error': 'Not authorized'}), 403
    
    # Track views for both managers and employees
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    if user_role in ['supervisor', 'group leader'] or goal.employee_id == current_user.id:
        # Update or create view record
        view_record = GoalView.query.filter_by(goal_id=goal_id, user_id=current_user.id).first()
        
        if view_record:
            view_record.last_viewed_at = datetime.utcnow()
        else:
            view_record = GoalView(goal_id=goal_id, user_id=current_user.id)
            db.session.add(view_record)
        
        db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/goals/notifications-summary')
@csrf.exempt
@login_required
def api_get_notifications_summary():
    """Get notification summary for managers"""
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    if user_role not in ['supervisor', 'group leader'] and not current_user.is_admin:
        return jsonify({'error': 'Not authorized'}), 403
    
    # Use the same logic as api_get_managed_employees to get all group members
    group_data = load_group_data(current_user.department_id)
    if not group_data:
        # Fallback to direct reports if no group data
        hierarchy_info = get_user_hierarchy_info(current_user.username, current_user.department_id)
        managed_employees = hierarchy_info.get('manages', [])
    else:
        # Get all group members (same logic as employee listing)
        name_mapping = get_username_to_fullname_mapping(current_user.department_id)
        reverse_mapping = {v: k for k, v in name_mapping.items()}
        
        # Get all people from the hierarchy
        hierarchy = group_data.get('hierarchy', {})
        all_group_members = set(hierarchy.keys())
        
        # Also include anyone from fullTimeMembersInfo who might not be in hierarchy
        full_time_members = group_data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
        all_group_members.update(full_time_members)
        
        # Convert to usernames and exclude self
        managed_employees = []
        for full_name in all_group_members:
            username = reverse_mapping.get(full_name)
            if username and username != current_user.username:
                managed_employees.append(username)
    
    if not managed_employees:
        return jsonify({
            'pending_approvals': 0,
            'new_comments': 0,
            'overdue_goals': 0,
            'total_notifications': 0
        })
    
    # Get employee IDs
    employee_ids = []
    for username in managed_employees:
        user = User.query.filter_by(username=username, department_id=current_user.department_id).first()
        if user:
            employee_ids.append(user.id)
    
    # Pending approvals
    pending_approvals = Goal.query.filter(
        Goal.employee_id.in_(employee_ids),
        Goal.employee_completed == True,
        Goal.supervisor_approved == False
    ).count()
    
    # New comments - count comments created after manager's last view of each goal
    new_comments = 0
    goals_with_comments = Goal.query.filter(Goal.employee_id.in_(employee_ids)).all()
    
    for goal in goals_with_comments:
        # Get the manager's last view of this goal
        last_view = GoalView.query.filter_by(
            goal_id=goal.id, 
            user_id=current_user.id
        ).first()
        
        if last_view:
            # Count comments after last view (exclude manager's own comments)
            new_comment_count = GoalComment.query.filter(
                GoalComment.goal_id == goal.id,
                GoalComment.created_at > last_view.last_viewed_at,
                GoalComment.user_id != current_user.id  # Exclude manager's own comments
            ).count()
            new_comments += new_comment_count
        else:
            # If never viewed, all non-manager comments are new
            new_comment_count = GoalComment.query.filter(
                GoalComment.goal_id == goal.id,
                GoalComment.user_id != current_user.id  # Exclude manager's own comments
            ).count()
            new_comments += new_comment_count
    
    # Overdue goals
    overdue_goals = Goal.query.filter(
        Goal.employee_id.in_(employee_ids),
        Goal.status == 'active',
        Goal.due_date < date.today()
    ).count()
    
    return jsonify({
        'pending_approvals': pending_approvals,
        'new_comments': new_comments,
        'overdue_goals': overdue_goals,
        'total_notifications': pending_approvals + new_comments + overdue_goals
    })

@app.route('/api/goals/pending-approvals')
@csrf.exempt
@login_required
def api_get_pending_approvals():
    """Get goals pending supervisor approval"""
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    if user_role not in ['supervisor', 'group leader'] and not current_user.is_admin:
        return jsonify({'error': 'Not authorized'}), 403
    
    # Use the same logic as api_get_managed_employees to get all group members
    group_data = load_group_data(current_user.department_id)
    if not group_data:
        # Fallback to direct reports if no group data
        hierarchy_info = get_user_hierarchy_info(current_user.username, current_user.department_id)
        managed_employees = hierarchy_info.get('manages', [])
    else:
        # Get all group members (same logic as employee listing)
        name_mapping = get_username_to_fullname_mapping(current_user.department_id)
        reverse_mapping = {v: k for k, v in name_mapping.items()}
        
        # Get all people from the hierarchy
        hierarchy = group_data.get('hierarchy', {})
        all_group_members = set(hierarchy.keys())
        
        # Also include anyone from fullTimeMembersInfo who might not be in hierarchy
        full_time_members = group_data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
        all_group_members.update(full_time_members)
        
        # Convert to usernames and exclude self
        managed_employees = []
        for full_name in all_group_members:
            username = reverse_mapping.get(full_name)
            if username and username != current_user.username:
                managed_employees.append(username)
    
    # Get employee IDs
    employee_ids = []
    for username in managed_employees:
        user = User.query.filter_by(username=username, department_id=current_user.department_id).first()
        if user:
            employee_ids.append(user.id)
    
    # Get pending goals
    pending_goals = Goal.query.filter(
        Goal.employee_id.in_(employee_ids),
        Goal.employee_completed == True,
        Goal.supervisor_approved == False
    ).all()
    
    name_mapping = get_username_to_fullname_mapping(current_user.department_id)
    
    return jsonify({
        'count': len(pending_goals),
        'goals': [{
            'id': goal.id,
            'title': goal.title,
            'employee_name': name_mapping.get(goal.employee.username, goal.employee.username),
            'employee_id': goal.employee_id,
            'due_date': goal.due_date.isoformat() if goal.due_date else None,
            'priority': goal.priority,
            'category': goal.category.name if goal.category else None
        } for goal in pending_goals]
    })

@app.route('/api/goals/categories')
@login_required
def api_get_goal_categories():
    """Get goal categories"""
    categories = GoalCategory.query.all()
    return jsonify([{
        'id': cat.id,
        'name': cat.name,
        'description': cat.description,
        'color': cat.color
    } for cat in categories])

@app.route('/api/goals/employees')
@login_required
def api_get_managed_employees():
    """Get employees managed by current user"""
    
    # DEBUG: Add these print statements
    print(f"DEBUG: Current user: {current_user.username}")
    print(f"DEBUG: Department: {current_user.department_id}")
    print(f"DEBUG: Is admin: {current_user.is_admin}")
    print(f"DEBUG: Is supervisor (DB): {current_user.is_supervisor}")
    
    # Check role from hierarchy
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    print(f"DEBUG: Role from hierarchy: {user_role}")
    
    # Check username mapping
    name_mapping = get_username_to_fullname_mapping(current_user.department_id)
    full_name = name_mapping.get(current_user.username)
    print(f"DEBUG: Username mapping: {current_user.username} -> {full_name}")
    print(f"DEBUG: All mappings: {name_mapping}")
    
    # ADMIN BYPASS: Admins can manage employees from specific department
    if current_user.is_admin:
        employees = []
        
        # Get department from query parameter for admins
        selected_department = request.args.get('department')
        if selected_department and selected_department in ['MET', 'CMP']:
            dept_list = [selected_department]
        elif current_user.department_id in ['MET', 'CMP']:
            dept_list = [current_user.department_id]
        else:
            # If no department specified and admin has no valid department, return empty
            return jsonify([])
        
        for dept_id in dept_list:
            users = User.query.filter_by(department_id=dept_id).all()
            dept_name_mapping = get_username_to_fullname_mapping(dept_id)
            
            for user in users:
                # Include everyone except other admins, and only if they're in the department hierarchy
                if not user.is_admin and user.username in dept_name_mapping:
                    # Determine if this person is a supervisor or group leader
                    user_role = get_user_role_from_hierarchy(user.username, dept_id)
                    role_display = f" ({user_role})" if user_role in ['supervisor', 'group leader'] else ""
                    
                    employees.append({
                        'id': user.id,
                        'username': user.username,
                        'full_name': dept_name_mapping[user.username] + role_display,
                        'email': user.email
                    })
        
        # Sort by role, then name
        def sort_key(emp):
            name = emp['full_name']
            if '(supervisor)' in name:
                return (0, name)
            elif '(group leader)' in name:
                return (1, name)
            else:
                return (2, name)
        
        employees.sort(key=sort_key)
        
        # Debug logging
        app.logger.info(f"Admin {current_user.username} loaded {len(employees)} employees from department: {dept_list[0] if dept_list else 'None'}")
        
        return jsonify(employees)
    
    # Regular supervisor/group leader logic - show all employees but exclude other managers
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    if user_role not in ['supervisor', 'group leader']:
        return jsonify({'error': 'Not authorized'}), 403
    
    # Get all group members but filter out other managers
    group_data = load_group_data(current_user.department_id)
    if not group_data:
        # Fallback to direct reports if no group data
        hierarchy_info = get_user_hierarchy_info(current_user.username, current_user.department_id)
        managed_usernames = hierarchy_info.get('manages', [])
        managed_names = hierarchy_info.get('manages_names', [])
        
        employees = []
        for i, username in enumerate(managed_usernames):
            user = User.query.filter_by(username=username, department_id=current_user.department_id).first()
            if user:
                full_name = managed_names[i] if i < len(managed_names) else username
                employees.append({
                    'id': user.id,
                    'username': username,
                    'full_name': full_name,
                    'email': user.email
                })
        return jsonify(employees)
    
    # Get all group members 
    name_mapping = get_username_to_fullname_mapping(current_user.department_id)
    reverse_mapping = {v: k for k, v in name_mapping.items()}
    
    # Get all people from the hierarchy
    hierarchy = group_data.get('hierarchy', {})
    all_group_members = set(hierarchy.keys())
    
    # Also include anyone from fullTimeMembersInfo who might not be in hierarchy
    full_time_members = group_data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
    all_group_members.update(full_time_members)
    
    employees = []
    for full_name in all_group_members:
        # Skip the current user (don't manage yourself)
        username = reverse_mapping.get(full_name)
        if not username or username == current_user.username:
            continue
            
        user = User.query.filter_by(username=username, department_id=current_user.department_id).first()
        if user and not user.is_admin:
            # Check if this person is a manager - if so, exclude them
            user_role_check = get_user_role_from_hierarchy(username, current_user.department_id)
            if user_role_check == 'supervisor':
                continue  # Skip other supervisors only
                
            employees.append({
                'id': user.id,
                'username': username,
                'full_name': full_name,
                'email': user.email
            })
    
    # Sort by full name for consistent ordering
    employees.sort(key=lambda x: x['full_name'])
    
    return jsonify(employees)

@app.route('/api/goals/stats')
@csrf.exempt
@login_required
def api_get_goal_stats():
    """Get goal statistics"""
    employee_id = request.args.get('employee_id', type=int)
    
    if employee_id:
        # Check permissions using group-wide logic (same as other goal APIs)
        employee = User.query.get_or_404(employee_id)
        user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
        is_employee_viewing_own = employee_id == current_user.id
        is_manager = user_role in ['supervisor', 'group leader']
        
        # Allow access if: admin, employee viewing own stats, or manager who can manage this employee using group-wide logic
        if not current_user.is_admin and not is_employee_viewing_own:
            if not is_manager:
                return jsonify({'error': 'Not authorized'}), 403
            
            # For managers, check group-wide access (same logic as main goals API)
            group_data = load_group_data(current_user.department_id)
            if not group_data:
                # Fallback to direct reports if no group data
                if not can_user_manage_goals_for(current_user.username, employee.username, current_user.department_id):
                    return jsonify({'error': 'Not authorized'}), 403
            else:
                # Get all group members
                name_mapping = get_username_to_fullname_mapping(current_user.department_id)
                reverse_mapping = {v: k for k, v in name_mapping.items()}
                
                # Get all people from the hierarchy
                hierarchy = group_data.get('hierarchy', {})
                all_group_members = set(hierarchy.keys())
                
                # Also include anyone from fullTimeMembersInfo
                full_time_members = group_data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
                all_group_members.update(full_time_members)
                
                # Convert to usernames and check if employee is in the group
                managed_usernames = []
                for full_name in all_group_members:
                    username = reverse_mapping.get(full_name)
                    if username and username != current_user.username:
                        managed_usernames.append(username)
                
                # Check if the employee is in the managed group
                if employee.username not in managed_usernames:
                    return jsonify({'error': 'Not authorized'}), 403
        goals_query = Goal.query.filter_by(employee_id=employee_id)
    else:
        # Stats for current user
        goals_query = Goal.query.filter_by(employee_id=current_user.id)
    
    total_goals = goals_query.count()
    active_goals = goals_query.filter_by(status='active').count()
    completed_goals = goals_query.filter_by(status='completed').count()
    overdue_goals = goals_query.filter(
        Goal.due_date < date.today(),
        Goal.status.in_(['active', 'draft'])
    ).count()
    
    # Calculate average progress
    active_goal_list = goals_query.filter_by(status='active').all()
    avg_progress = sum([g.progress_percentage for g in active_goal_list]) / len(active_goal_list) if active_goal_list else 0
    
    return jsonify({
        'total_goals': total_goals,
        'active_goals': active_goals,
        'completed_goals': completed_goals,
        'overdue_goals': overdue_goals,
        'avg_progress': round(avg_progress, 1)
    })

# Add these constants at the top of your file with other configurations
DASHBOARD_ROOT = os.path.join('server', 'content')

def get_dashboard_path(dashboard_type, identifier):
    """
    Get the path where the dashboard JSON file should be stored.
    
    Args:
        dashboard_type (str): Either 'department' or 'user'
        identifier (str/int): Department ID or User ID
    
    Returns:
        str: Full path to the dashboard JSON file
    """
    if dashboard_type == 'department':
        # Get department from the database
        department = Department.query.get(identifier)
        if not department:
            raise ValueError(f"Department not found with ID: {identifier}")
        
        # Path structure: server/content/DEPT_ID/department/dashboard.json
        return os.path.join(app.config['CONTENT_DIR'], 
                          department.id,
                          'department',
                          'dashboard.json')
    else:
        # Path structure: server/content/DEPT_ID/users/USER_ID/dashboard.json
        user = User.query.get(identifier)
        if not user:
            raise ValueError(f"User not found with ID: {identifier}")
        
        department = Department.query.get(user.department_id)
        if not department:
            raise ValueError(f"Department not found for user: {identifier}")
        
        return os.path.join(app.config['CONTENT_DIR'],
                          department.id,
                          'users',
                          user.username,
                          'dashboard.json')

@app.route('/save_dashboard', methods=['POST'])
@login_required
def save_dashboard():
    try:
        data = request.json
        print("Received data:", data)  # Debug print
        
        dashboard_type = data.get('dashboard_type')
        identifier = data.get('identifier')
        content = data.get('content')

        print(f"Dashboard type: {dashboard_type}")  # Debug print
        print(f"Identifier: {identifier}")  # Debug print

        # Validate inputs
        if not all([dashboard_type, identifier is not None, content]):
            return jsonify({'error': 'Missing required data'}), 400

        # Validate user permissions
        if dashboard_type == 'department':
            department = Department.query.get(identifier)  # Remove the int() conversion
            if not department:
                return jsonify({'error': f'Department not found with ID: {identifier}'}), 404
                
            if not (current_user.is_admin or 
                   (current_user.is_supervisor and current_user.department_id == department.id)):
                return jsonify({'error': 'Unauthorized'}), 403
        else:  # user dashboard
            if not (current_user.is_admin or current_user.id == identifier):
                return jsonify({'error': 'Unauthorized'}), 403

        # Get the path where the dashboard should be saved
        try:
            dashboard_path = get_dashboard_path(dashboard_type, identifier)
            print(f"Saving to path: {dashboard_path}")  # Debug print
        except ValueError as e:
            return jsonify({'error': str(e)}), 400

        # Ensure the directory exists
        os.makedirs(os.path.dirname(dashboard_path), exist_ok=True)
        
        # Save the dashboard content
        with open(dashboard_path, 'w') as f:
            json.dump(content, f, indent=2)

        return jsonify({'message': 'Dashboard saved successfully'})

    except Exception as e:
        app.logger.error(f"Error saving dashboard: {str(e)}")
        return jsonify({'error': str(e)}), 500

# Configure upload settings
UPLOAD_FOLDER = os.path.join('server', 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/upload_image', methods=['POST'])
@login_required
def upload_image():
    try:
        # Check if the post request has the file part
        if 'image' not in request.files:
            return jsonify({'error': 'No file part'}), 400
            
        file = request.files['image']
        if file.filename == '':
            return jsonify({'error': 'No selected file'}), 400
            
        if file and allowed_file(file.filename):
            # Secure the filename and add timestamp
            filename = secure_filename(file.filename)
            base, ext = os.path.splitext(filename)
            timestamp = int(time.time())
            filename = f"{base}_{timestamp}{ext}"
            
            # Ensure upload directory exists
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            
            # Save the file
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)
            
            # Generate URL for the uploaded file
            file_url = url_for('static', filename=f'uploads/{filename}')
            
            return jsonify({
                'url': file_url,
                'message': 'Image uploaded successfully'
            })
        else:
            return jsonify({'error': 'File type not allowed'}), 400

    except Exception as e:
        app.logger.error(f"Error uploading image: {str(e)}")
        return jsonify({'error': str(e)}), 500

# Add this temporary debug route after your other routes
@app.route('/debug-headers')
@login_required
def debug_headers():
    from flask import request
    import os
    
    debug_info = {
        'SCRIPT_NAME': request.environ.get('SCRIPT_NAME', 'NOT SET'),
        'APPLICATION_ROOT': app.config.get('APPLICATION_ROOT', 'NOT SET'),
        'REQUEST_URI': request.environ.get('REQUEST_URI', 'NOT SET'),
        'PATH_INFO': request.environ.get('PATH_INFO', 'NOT SET'),
        'HTTP_X_FORWARDED_FOR': request.environ.get('HTTP_X_FORWARDED_FOR', 'NOT SET'),
        'HTTP_X_FORWARDED_PROTO': request.environ.get('HTTP_X_FORWARDED_PROTO', 'NOT SET'),
        'HTTP_X_FORWARDED_HOST': request.environ.get('HTTP_X_FORWARDED_HOST', 'NOT SET'),
        'url_for_static_test': url_for('static', filename='test.css'),
        'url_for_login_test': url_for('login')
    }
    
    return f"<pre>{json.dumps(debug_info, indent=2)}</pre>"
    
# Add this to your app configuration
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Goals System Initialization
def init_goals_default_data():
    """Initialize default goal categories and templates"""
    # Create default categories if they don't exist
    default_categories = [
        {'name': 'Performance', 'description': 'Performance improvement goals', 'color': '#007bff'},
        {'name': 'Training', 'description': 'Skill development and training', 'color': '#28a745'},
        {'name': 'Development', 'description': 'Career development goals', 'color': '#ffc107'},
        {'name': 'Project', 'description': 'Project-based goals', 'color': '#dc3545'},
        {'name': 'Safety', 'description': 'Safety and compliance goals', 'color': '#6f42c1'},
    ]
    
    for cat_data in default_categories:
        if not GoalCategory.query.filter_by(name=cat_data['name']).first():
            category = GoalCategory(**cat_data, is_system_default=True)
            db.session.add(category)
    
    # Create default templates
    default_templates = [
        {
            'title': 'Complete Training Course',
            'description': 'Complete assigned training course and pass assessment',
            'category_id': GoalCategory.query.filter_by(name='Training').first().id if GoalCategory.query.filter_by(name='Training').first() else None,
            'default_duration_days': 30
        },
        {
            'title': 'Improve Process Efficiency',
            'description': 'Identify and implement process improvements to increase efficiency',
            'category_id': GoalCategory.query.filter_by(name='Performance').first().id if GoalCategory.query.filter_by(name='Performance').first() else None,
            'default_duration_days': 90
        },
        {
            'title': 'Safety Compliance Review',
            'description': 'Complete safety compliance review and address any issues',
            'category_id': GoalCategory.query.filter_by(name='Safety').first().id if GoalCategory.query.filter_by(name='Safety').first() else None,
            'default_duration_days': 14
        }
    ]
    
    for template_data in default_templates:
        if template_data['category_id'] and not GoalTemplate.query.filter_by(title=template_data['title']).first():
            template = GoalTemplate(**template_data)
            db.session.add(template)
    
    db.session.commit()
    print("Goals system initialized with default categories and templates.")

@app.route('/api/goals/<int:goal_id>', methods=['DELETE'])
@csrf.exempt
@login_required
def api_delete_goal(goal_id):
    """Delete a goal"""
    goal = Goal.query.get_or_404(goal_id)
    
    # Check permissions - only goal creator or admin can delete
    is_goal_creator = goal.supervisor_id == current_user.id
    
    # Allow deletion only if: admin or goal creator
    if not current_user.is_admin and not is_goal_creator:
        return jsonify({'error': 'Not authorized - only the goal creator or admin can delete this goal'}), 403
    
    try:
        # Delete related comments and views first (cascade should handle this, but being explicit)
        GoalComment.query.filter_by(goal_id=goal_id).delete()
        GoalView.query.filter_by(goal_id=goal_id).delete()
        
        # Delete the goal
        db.session.delete(goal)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Goal deleted successfully'}), 200
        
    except Exception as e:
        app.logger.error(f"Error deleting goal {goal_id}: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to delete goal'}), 500

@app.route('/api/goals/employee-notifications-summary')
@csrf.exempt
@login_required
def api_get_employee_notifications_summary():
    """Get notification summary for employees (manager comments on their goals)"""
    
    # Get all goals assigned to this user (where they are the employee)
    employee_goals = Goal.query.filter_by(employee_id=current_user.id).all()
    
    # If user has no goals assigned to them, no employee notifications
    if not employee_goals:
        return jsonify({
            'manager_comments': 0,
            'total_notifications': 0
        })
    
    # Count manager comments on employee's goals since they last viewed each goal
    manager_comments = 0
    
    for goal in employee_goals:
        # Get the employee's last view of this goal
        last_view = GoalView.query.filter_by(
            goal_id=goal.id, 
            user_id=current_user.id
        ).first()
        
        if last_view:
            # Get all comments after last view (not from employee)
            comments_after_view = GoalComment.query.join(User).filter(
                GoalComment.goal_id == goal.id,
                GoalComment.created_at > last_view.last_viewed_at,
                GoalComment.user_id != current_user.id  # Not from the employee themselves
            ).all()
            
            # Count manager comments using hierarchy-based detection
            manager_comment_count = sum(1 for comment in comments_after_view 
                                      if is_user_manager(comment.user, current_user.department_id))
            manager_comments += manager_comment_count
        else:
            # If never viewed, get all comments (not from employee)
            all_comments = GoalComment.query.join(User).filter(
                GoalComment.goal_id == goal.id,
                GoalComment.user_id != current_user.id  # Not from the employee themselves
            ).all()
            
            # Count manager comments using hierarchy-based detection
            manager_comment_count = sum(1 for comment in all_comments 
                                      if is_user_manager(comment.user, current_user.department_id))
            manager_comments += manager_comment_count
    
    return jsonify({
        'manager_comments': manager_comments,
        'total_notifications': manager_comments
    })

@app.route('/api/goals/with-new-comments')
@csrf.exempt
@login_required
def api_get_goals_with_new_comments():
    """Get goals that have new comments since manager last viewed them"""
    user_role = get_user_role_from_hierarchy(current_user.username, current_user.department_id)
    if user_role not in ['supervisor', 'group leader'] and not current_user.is_admin:
        return jsonify({'error': 'Not authorized'}), 403
    
    # Use the same logic as api_get_managed_employees to get all group members
    group_data = load_group_data(current_user.department_id)
    if not group_data:
        # Fallback to direct reports if no group data
        hierarchy_info = get_user_hierarchy_info(current_user.username, current_user.department_id)
        managed_employees = hierarchy_info.get('manages', [])
    else:
        # Get all group members (same logic as employee listing)
        name_mapping = get_username_to_fullname_mapping(current_user.department_id)
        reverse_mapping = {v: k for k, v in name_mapping.items()}
        
        # Get all people from the hierarchy
        hierarchy = group_data.get('hierarchy', {})
        all_group_members = set(hierarchy.keys())
        
        # Also include anyone from fullTimeMembersInfo who might not be in hierarchy
        full_time_members = group_data.get('fullTimeMembersInfo', {}).get('fullTimeMembersInGroup', [])
        all_group_members.update(full_time_members)
        
        # Convert to usernames and exclude self
        managed_employees = []
        for full_name in all_group_members:
            username = reverse_mapping.get(full_name)
            if username and username != current_user.username:
                managed_employees.append(username)
    
    # Get employee IDs
    employee_ids = []
    for username in managed_employees:
        user = User.query.filter_by(username=username, department_id=current_user.department_id).first()
        if user:
            employee_ids.append(user.id)
    
    goals_with_new_comments = []
    
    # Get all goals for managed employees
    managed_goals = Goal.query.filter(Goal.employee_id.in_(employee_ids)).all()
    
    name_mapping = get_username_to_fullname_mapping(current_user.department_id)
    
    for goal in managed_goals:
        # Get the latest comment for this goal (not from manager)
        latest_comment = GoalComment.query.filter(
            GoalComment.goal_id == goal.id,
            GoalComment.user_id != current_user.id  # Not manager's own comment
        ).order_by(GoalComment.created_at.desc()).first()
        
        if latest_comment:
            # Get when the manager last viewed this goal
            last_view = GoalView.query.filter_by(goal_id=goal.id, user_id=current_user.id).first()
            
            # If no view record exists, or latest comment is newer than last view
            if not last_view or latest_comment.created_at > last_view.last_viewed_at:
                goals_with_new_comments.append({
                    'id': goal.id,
                    'title': goal.title,
                    'employee_name': name_mapping.get(goal.employee.username, goal.employee.username),
                    'employee_id': goal.employee_id,
                    'latest_comment': latest_comment.comment,
                    'latest_comment_user': name_mapping.get(latest_comment.user.username, latest_comment.user.username),
                    'latest_comment_date': latest_comment.created_at.isoformat(),
                    'category': goal.category.name if goal.category else None
                })
    
    return jsonify({
        'count': len(goals_with_new_comments),
        'goals': goals_with_new_comments
    })

@app.route('/api/goals/my-goals-with-manager-comments')
@csrf.exempt
@login_required
def api_get_my_goals_with_manager_comments():
    """Get employee's goals that have manager comments since last viewed (GoalView approach)"""
    try:
        employee_goals = Goal.query.filter_by(employee_id=current_user.id).all()
        goals_with_comments = []
        
        for goal in employee_goals:
            # Get employee's last view of THIS goal
            last_view = GoalView.query.filter_by(
                goal_id=goal.id, 
                user_id=current_user.id  # Employee, not manager
            ).first()
            
            # Get latest manager comment since employee's last view
            if last_view:
                # Get all comments after last view (not from employee)
                comments_after_view = GoalComment.query.join(User).filter(
                    GoalComment.goal_id == goal.id,
                    GoalComment.created_at > last_view.last_viewed_at,
                    GoalComment.user_id != current_user.id
                ).order_by(GoalComment.created_at.desc()).all()
                
                # Find latest manager comment using hierarchy-based detection
                latest_comment = next((comment for comment in comments_after_view 
                                     if is_user_manager(comment.user, current_user.department_id)), None)
            else:
                # Employee never viewed this goal - get all comments (not from employee)
                all_comments = GoalComment.query.join(User).filter(
                    GoalComment.goal_id == goal.id,
                    GoalComment.user_id != current_user.id
                ).order_by(GoalComment.created_at.desc()).all()
                
                # Find latest manager comment using hierarchy-based detection
                latest_comment = next((comment for comment in all_comments 
                                     if is_user_manager(comment.user, current_user.department_id)), None)
            
            if latest_comment:
                goals_with_comments.append({
                    'id': goal.id,
                    'title': goal.title,
                    'status': goal.status,
                    'due_date': goal.due_date.isoformat() if goal.due_date else None,
                    'latest_comment': latest_comment.comment,
                    'latest_comment_date': latest_comment.created_at.isoformat()
                })
        
        return jsonify({'success': True, 'goals': goals_with_comments})
        
    except Exception as e:
        print(f"Error loading employee notifications: {e}")
        return jsonify({'success': False, 'message': 'Failed to load notifications'}), 500

@app.route('/api/goals/mark-employee-notifications-viewed', methods=['POST'])
@csrf.exempt
@login_required  
def api_mark_employee_notifications_viewed():
    """Mark all employee's goals as viewed using GoalView timestamps"""
    try:
        employee_goals = Goal.query.filter_by(employee_id=current_user.id).all()
        
        for goal in employee_goals:
            # Update or create GoalView record for this employee
            view_record = GoalView.query.filter_by(
                goal_id=goal.id, 
                user_id=current_user.id
            ).first()
            
            if view_record:
                view_record.last_viewed_at = datetime.utcnow()
            else:
                view_record = GoalView(
                    goal_id=goal.id, 
                    user_id=current_user.id,
                    last_viewed_at=datetime.utcnow()
                )
                db.session.add(view_record)
        
        db.session.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        print(f"Error marking notifications as viewed: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Failed to mark as viewed'}), 500

def add_missing_columns():
    """Add missing database columns for new features"""
    try:
        # Check if viewed_by_employee column exists in goal_comment table
        with db.engine.begin() as conn:
            result = conn.execute(db.text("PRAGMA table_info(goal_comment)"))
            columns = [row[1] for row in result.fetchall()]
            
            if 'viewed_by_employee' not in columns:
                print("Adding missing 'viewed_by_employee' column to goal_comment table...")
                conn.execute(db.text("ALTER TABLE goal_comment ADD COLUMN viewed_by_employee BOOLEAN DEFAULT 0"))
                print("Column added successfully.")
                
    except Exception as e:
        print(f"Error adding missing columns: {e}")

if __name__ == '__main__':
    # Initialize the database and tables
    with app.app_context():
        try:
            # Test if we can access the user table with the current schema
            User.query.first()
            print("Database schema is up to date.")
            
            # Initialize goals system with default data
            init_goals_default_data()
        except Exception as e:
            print(f"Database schema issue detected: {str(e)}")
            print("Recreating database tables...")
            # Drop all tables and recreate them
            db.drop_all()
            db.create_all()
            
            # Create a default admin user
            admin = User(
                username='admin',
                email='admin@example.com',
                is_supervisor=True,
                is_admin=True
            )
            admin.set_password('admin')  # Change this in production!
            
            # Create a default department
            metrology_dept = Department(
                id="MET",
                name="Metrology",
                description="Metrology department for measurement and analysis"
            )
            
            # Add to database
            db.session.add(admin)
            db.session.add(metrology_dept)
            db.session.commit()
            
            print("Database recreated with default admin user and department.")
            
            # Initialize goals system with default data
            init_goals_default_data()
    
    # Create necessary directories for uploads if they don't exist
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'google_sheets_data'), exist_ok=True)
    
    # Check if SSL certificate files exist, create self-signed if not
    cert_path = 'ssl/cert.pem'
    key_path = 'ssl/key.pem'
    
    if not (os.path.exists(cert_path) and os.path.exists(key_path)):
        # Create directory for SSL files if it doesn't exist
        os.makedirs('ssl', exist_ok=True)
        
        # Create self-signed certificate
        print("Generating self-signed SSL certificate...")
        try:
            # Try using Python's built-in cryptography support instead of relying on OpenSSL command
            from cryptography import x509
            from cryptography.x509.oid import NameOID
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.primitives.asymmetric import rsa
            from cryptography.hazmat.primitives import serialization
            import datetime
            
            # Generate private key
            private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048
            )
            
            # Write private key
            with open(key_path, "wb") as f:
                f.write(private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            
            # Build certificate
            subject = issuer = x509.Name([
                x509.NameAttribute(NameOID.COMMON_NAME, u"localhost"),
            ])
            
            cert = x509.CertificateBuilder().subject_name(
                subject
            ).issuer_name(
                issuer
            ).public_key(
                private_key.public_key()
            ).serial_number(
                x509.random_serial_number()
            ).not_valid_before(
                datetime.datetime.utcnow()
            ).not_valid_after(
                # Valid for 1 year
                datetime.datetime.utcnow() + datetime.timedelta(days=365)
            ).add_extension(
                x509.SubjectAlternativeName([x509.DNSName(u"localhost")]),
                critical=False,
            ).sign(private_key, hashes.SHA256())
            
            # Write certificate
            with open(cert_path, "wb") as f:
                f.write(cert.public_bytes(serialization.Encoding.PEM))
                
            print(f"SSL certificate created at {cert_path} and {key_path}")
        except ImportError:
            print("Cryptography package not installed. Trying OpenSSL command as fallback...")
        try:
            import subprocess
                # Add -config option with null config for Windows compatibility
            subprocess.run([
                'openssl', 'req', '-x509', '-newkey', 'rsa:4096', '-nodes',
                    '-out', cert_path, '-keyout', key_path, '-days', '365', 
                    '-subj', '/CN=localhost', '-config', 'NUL'
            ])
            print(f"SSL certificate created at {cert_path} and {key_path}")
        except Exception as e:
            print(f"Error creating SSL certificate: {str(e)}")
            print("Running without HTTPS. Install OpenSSL or the cryptography package to enable HTTPS.")
            app.run(debug=True, host='0.0.0.0', port=5000)
            exit()
        except Exception as e:
            print(f"Error creating SSL certificate with cryptography: {str(e)}")
            print("Running without HTTPS.")
            app.run(debug=True, host='0.0.0.0', port=5000)
            exit()
    
    # Determine if we should use HTTPS
    use_https = os.path.exists(cert_path) and os.path.exists(key_path)
    
    # Get host address for LAN access
    import socket
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    
    if use_https:
        print(f"Running with HTTPS on https://localhost:5000 or https://{local_ip}:5000")
        # Create an SSL context manually for Python 3.12 compatibility
        ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ssl_context.load_cert_chain(cert_path, key_path)
        app.run(debug=True, host='0.0.0.0', port=5000, ssl_context=ssl_context)
    else:
        print(f"Running without HTTPS on http://localhost:5000 or http://{local_ip}:5000")
        app.run(debug=True, host='0.0.0.0', port=5000) 