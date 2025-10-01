"""
Training Chart Coordinator

Handles training matrix generation for MET department including individual and department-wide matrices.
"""

import logging
from pathlib import Path
from datetime import datetime
from .base_coordinator import BaseCoordinator


class TrainingCoordinator(BaseCoordinator):
    """
    Coordinator for training matrix charts (MET department only).
    
    Handles both individual employee training matrices and department-wide matrices
    with proper file organization and naming conventions.
    """
    
    def prepare_data(self, all_data, department_id, username=None, **kwargs):
        """
        Prepare training data for matrix generation.
        
        Args:
            all_data (dict): All loaded data from DataManager
            department_id (str): Department identifier (must be 'MET')
            username (str, optional): Username for individual matrices
            
        Returns:
            dict: Training data ready for matrix generation
        """
        if department_id != 'MET':
            raise ValueError("Training matrices are only available for MET department")
        
        training_data = all_data.get('training')
        if not training_data or training_data.get('status') != 'success':
            raise ValueError("No valid training data available")
        
        return training_data.get('data', {})
    
    def generate_chart(self, data, department_id, username=None, **kwargs):
        """
        Generate training matrices using the visualization module.
        
        Args:
            data: Prepared training data
            department_id (str): Department identifier
            username (str, optional): Username for individual matrices
            
        Returns:
            dict: Dictionary of category names to HTML content
        """
        if username:
            # Individual employee training matrices
            from visualizations.training_plots import plot_employee_skill_completion_by_category
            
            # Find the employee's full name from training data
            employee_full_name = self._find_employee_full_name(username, data)
            if not employee_full_name:
                raise ValueError(f"Employee {username} not found in training data")
            
            return plot_employee_skill_completion_by_category(data, employee_full_name, department_id)
        else:
            # Department-wide training matrices
            from visualizations.training_plots import plot_skill_completion_by_category
            return plot_skill_completion_by_category(data, department_id)
    
    def save_chart(self, figure, output_dir, timestamp=None, username=None, **kwargs):
        """
        Save training matrices with appropriate naming.
        
        Args:
            figure (dict): Dictionary of category names to HTML content (from generate_chart)
            output_dir (Path): Directory to save charts
            timestamp (str, optional): Timestamp for filename
            username (str, optional): Username for individual matrices
        """
        if timestamp is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        if not isinstance(figure, dict):
            logging.error("Training coordinator expects a dict of matrices")
            return
        
        # Rename for clarity - this is actually a dict of matrices
        matrices = figure
        
        # Determine prefix based on type
        prefix = "INDIVIDUAL" if username else "DEPARTMENT"
        
        try:
            for category_name, html_content in matrices.items():
                # Create safe category name for filename
                safe_category_name = category_name.replace(' ', '_').replace('&', 'and').replace('/', '_')
                
                # Create filename
                training_file = output_dir / f"{prefix}_{safe_category_name}_{timestamp}.html"
                latest_file = f"{prefix}_{safe_category_name}_latest.html"
                
                # Save the HTML content
                with open(training_file, 'w', encoding='utf-8') as f:
                    f.write(html_content)
                
                # Create symlink to latest
                from chart_generation.utils import create_latest_symlink
                create_latest_symlink(training_file, latest_file)
                
                logging.info(f"Saved training matrix: {training_file}")
                
        except Exception as e:
            logging.error(f"Failed to save training matrices: {e}")
    
    def generate_and_save_all_matrices(self, all_data, department_id, output_dir, current_employees, current_supervisors):
        """
        Generate and save all training matrices (department + individual + supervisor copies).
        
        Args:
            all_data (dict): All loaded data from DataManager
            department_id (str): Department identifier
            output_dir (Path): Base output directory
            current_employees (list): List of current employee usernames
            current_supervisors (list): List of current supervisor usernames
            
        Returns:
            dict: Mapping of usernames to their individual matrices
        """
        if department_id != 'MET':
            logging.info(f"Training matrices not available for {department_id} department")
            return {}
        
        try:
            # Generate department-wide matrices
            dept_data = self.prepare_data(all_data, department_id)
            dept_matrices = self.generate_chart(dept_data, department_id)
            
            if dept_matrices:
                # Save department matrices to main charts directory
                self.save_chart(dept_matrices, output_dir)
                logging.info(f"Generated {len(dept_matrices)} department training matrices")
                
                # Copy department matrices to each supervisor's directory
                import os
                project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                for supervisor in current_supervisors:
                    supervisor_charts_dir = Path(project_root) / "server" / "static" / "charts" / department_id.lower() / "users" / supervisor
                    supervisor_charts_dir.mkdir(parents=True, exist_ok=True)
                    self.save_chart(dept_matrices, supervisor_charts_dir)
                logging.info(f"Copied department matrices to {len(current_supervisors)} supervisor directories")
            
            # Generate individual matrices for all employees
            all_individual_matrices = {}
            employees_data = dept_data.get('employees', {})
            
            # Create mapping from full names to normalized usernames
            name_to_username = self._create_name_to_username_mapping(employees_data.keys(), current_employees)
            
            # Generate individual matrices for each employee found in training data
            for employee_full_name, employee_username in name_to_username.items():
                try:
                    individual_matrices = self.generate_chart(dept_data, department_id, employee_username)
                    
                    if individual_matrices:
                        # Create employee directory
                        from scripts.generate_department_charts import project_root
                        employee_charts_dir = Path(project_root) / "server" / "static" / "charts" / department_id.lower() / "users" / employee_username
                        employee_charts_dir.mkdir(parents=True, exist_ok=True)
                        
                        # Save individual matrices
                        self.save_chart(individual_matrices, employee_charts_dir, username=employee_username)
                        
                        # Store for later use
                        all_individual_matrices[employee_username] = individual_matrices
                        
                        logging.info(f"Generated {len(individual_matrices)} individual training matrices for {employee_full_name} -> {employee_username}")
                    
                except Exception as e:
                    logging.warning(f"Failed to generate training matrices for {employee_full_name}: {e}")
            
            return all_individual_matrices
            
        except Exception as e:
            logging.error(f"Error generating training matrices: {e}")
            return {}
    
    def _find_employee_full_name(self, username, training_data):
        """Find employee's full name in training data based on username"""
        try:
            from chart_generation.api import get_current_employees
            from data.department_config import normalize_username
            
            # Get all employee names from training data
            employees_data = training_data.get('employees', {})
            
            # Try to match username to full name
            for employee_full_name in employees_data.keys():
                # Normalize the full name and compare
                if normalize_username(employee_full_name) == username:
                    return employee_full_name
            
            return None
            
        except Exception as e:
            logging.error(f"Error finding full name for {username}: {e}")
            return None
    
    def _create_name_to_username_mapping(self, employee_full_names, current_employees):
        """Create mapping from full names to normalized usernames"""
        try:
            from data.department_config import normalize_username
            
            name_to_username = {}
            
            for employee_full_name in employee_full_names:
                # Find matching normalized username
                for username in current_employees:
                    # Try to match based on first/last name
                    name_parts = employee_full_name.lower().split()
                    if len(name_parts) >= 2:
                        first_initial = name_parts[0][0] if name_parts[0] else ''
                        last_name = name_parts[-1] if name_parts else ''
                        expected_username = f"{first_initial}{last_name}".lower()
                        if username == expected_username:
                            name_to_username[employee_full_name] = username
                            break
            
            return name_to_username
            
        except Exception as e:
            logging.error(f"Error creating name to username mapping: {e}")
            return {}
    
    def _get_widget_title(self, matrix_type=None, category=None, **kwargs):
        """Get appropriate widget title based on matrix type"""
        if matrix_type == 'individual':
            return f"Individual Training Progress - {category}" if category else "Individual Training Progress"
        else:
            return f"Department Skills Matrix - {category}" if category else "Department Skills Matrix"
    
    def _get_default_height(self):
        """Training matrices vary in height based on content"""
        return 700  # Will be overridden based on category in widget config 