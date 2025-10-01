from flask import Flask, render_template, request, jsonify, send_from_directory, session, send_file
import os
import json
import sqlite3
from datetime import datetime
import glob
import tempfile
import requests
import socket

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-in-production'  # Change this in production

# Configuration - adjust these paths as needed
try:
    from config import (NETWORK_DRIVE_PATH, LOG_FILE, DEBUG, HOST, PORT, 
                       GUI_AUTOMATION_TIMEOUT, CLICK_DELAY, FILE_OPEN_DELAY, PYAUTOGUI_FAILSAFE,
                       USE_HTTPS, SSL_CERT_FILE, SSL_KEY_FILE, EMAIL_NOTIFICATIONS_ENABLED,
                       GOOGLE_APPS_SCRIPT_WEBHOOK_URL, SUPERVISOR_EMAIL, SUPERVISOR_CC, SUPERVISOR_BCC)
    print("Using configuration from config.py")
except ImportError:
    print("No config.py found, using default configuration")
    print("Copy config_template.py to config.py and update the network drive path")
    #NETWORK_DRIVE_PATH = r"\\your-network-drive\path"  # Update this to your actual network drive path
    # Default HTTPS settings
    USE_HTTPS = False
    SSL_CERT_FILE = None
    SSL_KEY_FILE = None
    LOG_FILE = "so_analysis_log.json"
    DEBUG = True
    HOST = '0.0.0.0'
    PORT = 5000
    GUI_AUTOMATION_TIMEOUT = 30
    CLICK_DELAY = 0.5
    FILE_OPEN_DELAY = 2
    PYAUTOGUI_FAILSAFE = True

# Database configuration
DATABASE_FILE = "analysis_results.db"

def init_database():
    """Initialize the SQLite database with required tables"""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    # Create analysis_results table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS analysis_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            so_number TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            acceptable BOOLEAN NOT NULL,
            reason TEXT,
            comments TEXT,
            folder_path TEXT,
            dat_files TEXT,  -- JSON array of DAT file names
            metrology_comments TEXT,  -- Comments from Metrology
            supervisor_name TEXT,  -- Name of supervisor who reviewed
            workflow_status TEXT DEFAULT 'completed',  -- completed, pending_review
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create comments table for follow-up comments
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS analysis_comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analysis_id INTEGER NOT NULL,
            comment_text TEXT NOT NULL,
            commenter_name TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (analysis_id) REFERENCES analysis_results (id)
        )
    ''')
    
    # Create pending_reviews table for Metrology submissions awaiting supervisor review
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pending_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            so_number TEXT NOT NULL UNIQUE,
            metrology_comments TEXT,
            folder_path TEXT,
            dat_files TEXT,  -- JSON array of DAT file names
            html_files TEXT,  -- JSON array of HTML file names
            stability_results TEXT,  -- JSON of stability analysis results
            submitted_by TEXT DEFAULT 'Metrology',
            submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            email_sent BOOLEAN DEFAULT 0
        )
    ''')
    
    # Add new columns to existing tables if they don't exist
    try:
        cursor.execute('ALTER TABLE analysis_results ADD COLUMN metrology_comments TEXT')
        print("Added metrology_comments column")
    except sqlite3.OperationalError:
        pass
    
    try:
        cursor.execute('ALTER TABLE analysis_results ADD COLUMN supervisor_name TEXT')
        print("Added supervisor_name column")
    except sqlite3.OperationalError:
        pass
    
    try:
        cursor.execute('ALTER TABLE analysis_results ADD COLUMN workflow_status TEXT DEFAULT "completed"')
        print("Added workflow_status column")
    except sqlite3.OperationalError:
        pass
    
    try:
        cursor.execute('ALTER TABLE pending_reviews ADD COLUMN technician_name TEXT')
        print("Added technician_name column to pending_reviews")
    except sqlite3.OperationalError:
        pass
    
    # Add commenter_name column to existing analysis_comments table if it doesn't exist
    try:
        cursor.execute('ALTER TABLE analysis_comments ADD COLUMN commenter_name TEXT')
        print("Added commenter_name column to existing analysis_comments table")
    except sqlite3.OperationalError:
        # Column already exists, ignore
        pass
    
    conn.commit()
    conn.close()

def save_analysis_to_db(so_number, acceptable, reason, comments, folder_path, dat_files):
    """Save analysis result to database"""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO analysis_results 
        (so_number, timestamp, acceptable, reason, comments, folder_path, dat_files)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        so_number,
        datetime.now().isoformat(),
        acceptable,
        reason if not acceptable else '',
        comments if acceptable else '',
        folder_path,
        json.dumps(dat_files) if dat_files else '[]'
    ))
    
    conn.commit()
    conn.close()

def get_analysis_history():
    """Get all analysis results from database with their comments"""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, so_number, timestamp, acceptable, reason, comments, 
               folder_path, dat_files, created_at
        FROM analysis_results 
        ORDER BY created_at DESC
    ''')
    
    results = []
    for row in cursor.fetchall():
        # Get follow-up comments for this analysis
        cursor.execute('''
            SELECT comment_text, commenter_name, timestamp
            FROM analysis_comments 
            WHERE analysis_id = ?
            ORDER BY timestamp ASC
        ''', (row[0],))
        
        follow_up_comments = [{'text': comment[0], 'commenter_name': comment[1], 'timestamp': comment[2]} 
                             for comment in cursor.fetchall()]
        
        results.append({
            'id': row[0],
            'so_number': row[1],
            'timestamp': row[2],
            'acceptable': bool(row[3]),
            'reason': row[4],
            'comments': row[5],
            'folder_path': row[6],
            'dat_files': json.loads(row[7]) if row[7] else [],
            'created_at': row[8],
            'follow_up_comments': follow_up_comments
        })
    
    conn.close()
    return results

def add_analysis_comment(analysis_id, comment_text, commenter_name):
    """Add a follow-up comment to an analysis result"""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    timestamp = datetime.now().isoformat()
    cursor.execute('''
        INSERT INTO analysis_comments (analysis_id, comment_text, commenter_name, timestamp)
        VALUES (?, ?, ?, ?)
    ''', (analysis_id, comment_text, commenter_name, timestamp))
    
    conn.commit()
    conn.close()
    return timestamp


def load_log():
    """Load the existing log file or create empty log"""
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, 'r') as f:
                return json.load(f)
        except:
            return []
    return []

def save_log(log_data):
    """Save log data to centralized log file"""
    # Ensure directory exists if LOG_FILE contains a path
    log_dir = os.path.dirname(LOG_FILE)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)
    
    with open(LOG_FILE, 'w') as f:
        json.dump(log_data, f, indent=2)

def log_to_json(log_entry):
    """Add a new entry to the JSON log file"""
    try:
        # Load existing log data
        log_data = load_log()
        
        # Add the new entry
        log_data.append(log_entry)
        
        # Save back to file
        save_log(log_data)
        
        print(f"Added entry to JSON log: SO {log_entry.get('so_number', 'Unknown')}")
        
    except Exception as e:
        print(f"Warning: Could not write to JSON log: {str(e)}")
        # Don't fail the main operation if JSON logging fails

def find_performance_plots(so_number):
    """Find performance plots for a given SO number"""
    try:
        # Construct the path: NetworkDrive/SO_Number_CustomerName/EngOnly/SO_xxxxxx/Performance Analysis
        # The main folder starts with the SO number but may contain additional info like customer name
        
        # Search for folders that start with the SO number
        so_pattern = os.path.join(NETWORK_DRIVE_PATH, f"{so_number}*")
        print(f"DEBUG: Searching for folders with pattern: {so_pattern}")
        
        # First, check if the network drive path exists
        if not os.path.exists(NETWORK_DRIVE_PATH):
            return {'success': False, 'error': f'Network drive path not accessible: {NETWORK_DRIVE_PATH}'}
        
        # First try direct folder check for common patterns
        print("DEBUG: Trying direct folder checks for common patterns")
        direct_patterns = [
            f"{so_number}",
            f"{so_number}_*",
            f"{so_number} *",
            f"{so_number}-*"
        ]
        
        matching_so_folders = []
        for pattern in direct_patterns:
            test_path = os.path.join(NETWORK_DRIVE_PATH, pattern)
            print(f"DEBUG: Testing direct pattern: {test_path}")
            matches = glob.glob(test_path)
            if matches:
                print(f"DEBUG: Direct pattern found: {matches}")
                matching_so_folders = matches
                break
        
        # If no direct matches, try the original glob pattern
        if not matching_so_folders:
            print("DEBUG: No direct matches, trying glob pattern")
            matching_so_folders = glob.glob(so_pattern)
            print(f"DEBUG: Glob pattern matched {len(matching_so_folders)} folders: {matching_so_folders}")
        
        if not matching_so_folders:
            # Try alternative patterns
            alternative_patterns = [
                os.path.join(NETWORK_DRIVE_PATH, f"*{so_number}*"),  # SO number anywhere in name
                os.path.join(NETWORK_DRIVE_PATH, f"{so_number} *"),   # SO number followed by space
                os.path.join(NETWORK_DRIVE_PATH, f"{so_number}_*"),   # SO number followed by underscore
                os.path.join(NETWORK_DRIVE_PATH, f"{so_number}-*"),   # SO number followed by dash
            ]
            
            for pattern in alternative_patterns:
                print(f"DEBUG: Trying alternative pattern: {pattern}")
                alt_matches = glob.glob(pattern)
                if alt_matches:
                    print(f"DEBUG: Alternative pattern found matches: {alt_matches}")
                    matching_so_folders = alt_matches
                    break
        
        if not matching_so_folders:
            error_msg = f'No folder found for SO number {so_number}.\n'
            error_msg += f'Network path: {NETWORK_DRIVE_PATH}\n'
            error_msg += f'Searched pattern: {so_pattern}\n'
            error_msg += f'Try checking if the folder exists and starts with "{so_number}"'
            return {'success': False, 'error': error_msg}
        
        # Use the first matching folder (there should typically be only one)
        main_so_folder = matching_so_folders[0]
        eng_only_folder = os.path.join(main_so_folder, "EngOnly")
        
        if not os.path.exists(eng_only_folder):
            return {'success': False, 'error': f'EngOnly folder not found in {os.path.basename(main_so_folder)}'}
        
        # Find the SO_xxxxxx folder inside EngOnly (might have different formatting)
        so_inner_pattern = os.path.join(eng_only_folder, f"SO_{so_number}*")
        matching_inner_folders = glob.glob(so_inner_pattern)
        
        if not matching_inner_folders:
            # Try alternative patterns
            so_inner_pattern = os.path.join(eng_only_folder, f"SO{so_number}*")
            matching_inner_folders = glob.glob(so_inner_pattern)
        
        if not matching_inner_folders:
            return {'success': False, 'error': f'No SO_{so_number} folder found in EngOnly directory'}
        
        # Use the first matching inner folder
        inner_so_folder = matching_inner_folders[0]
        performance_analysis_folder = os.path.join(inner_so_folder, "Performance Analysis")
        
        if not os.path.exists(performance_analysis_folder):
            return {'success': False, 'error': f'Performance Analysis folder not found in {os.path.basename(inner_so_folder)}'}
        
        # Get all DAT files in the folder
        plot_files = []
        for ext in ['*.dat']:
            plot_files.extend(glob.glob(os.path.join(performance_analysis_folder, ext)))
        
        if not plot_files:
            return {'success': False, 'error': 'Performance Analysis folder found but contains no DAT files'}
        
        return {
            'success': True,
            'folder_path': performance_analysis_folder,
            'plot_files': [os.path.basename(f) for f in plot_files],
            'full_paths': plot_files,
            'main_folder': os.path.basename(main_so_folder),
            'inner_folder': os.path.basename(inner_so_folder)
        }
        
    except Exception as e:
        return {'success': False, 'error': str(e)}

@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')

@app.route('/api/find_plots', methods=['POST'])
def find_plots():
    """API endpoint to find performance plots for SO number"""
    data = request.get_json()
    so_number = data.get('so_number', '').strip()
    
    if not so_number or len(so_number) != 6 or not so_number.isdigit():
        return jsonify({'success': False, 'error': 'Please enter a valid 6-digit SO number'})
    
    result = find_performance_plots(so_number)
    
    # Store the folder path in session for secure file serving
    if result['success']:
        session['current_folder_path'] = result['folder_path']
        session['current_so_number'] = so_number
    
    return jsonify(result)

@app.route('/api/submit_analysis', methods=['POST'])
def submit_analysis():
    """API endpoint to submit analysis results"""
    data = request.get_json()
    
    # Validate required fields
    required_fields = ['so_number', 'acceptable']
    for field in required_fields:
        if field not in data:
            return jsonify({'success': False, 'error': f'Missing required field: {field}'})
    
    so_number = data['so_number']
    acceptable = data['acceptable']
    
    # Validate conditional fields
    if not acceptable and not data.get('reason'):
        return jsonify({'success': False, 'error': 'Reason is required when results are unacceptable'})
    
    # Get folder path and dat files from session (if available)
    folder_path = session.get('current_folder_path', '')
    dat_files = []
    
    # Try to get DAT files from the folder
    if folder_path and os.path.exists(folder_path):
        dat_files = [f for f in os.listdir(folder_path) if f.endswith('.dat')]
    
    # Save to database
    save_analysis_to_db(
        so_number=so_number,
        acceptable=acceptable,
        reason=data.get('reason', '') if not acceptable else '',
        comments=data.get('comments', '') if acceptable else '',
        folder_path=folder_path,
        dat_files=dat_files
    )
    
    # Also save to JSON for backward compatibility
    log_entry = {
        'so_number': so_number,
        'timestamp': datetime.now().isoformat(),
        'acceptable': acceptable,
        'reason': data.get('reason', '') if not acceptable else '',
        'comments': data.get('comments', '') if acceptable else ''
    }
    
    log_data = load_log()
    log_data.append(log_entry)
    save_log(log_data)
    
    # Clean up DAT files from controller after analysis submission
    try:
        if dat_files:  # Only try cleanup if there are files to clean
            print(f"Cleaning up {len(dat_files)} DAT files from controller after analysis submission...")
            import automation1 as a1
            controller = a1.Controller.connect()
            
            for dat_file in dat_files:
                try:
                    controller.files.delete(dat_file)
                    print(f"Cleaned up: {dat_file}")
                except Exception as e:
                    print(f"Warning: Could not delete {dat_file}: {e}")
            
            print("DAT file cleanup completed")
    except ImportError:
        print("Warning: Could not cleanup DAT files - Automation1 API not available")
    except Exception as e:
        print(f"Warning: Error during DAT file cleanup: {e}")
    
    return jsonify({'success': True, 'message': 'Analysis logged successfully and files cleaned up'})

@app.route('/api/get_log')
def get_log():
    """API endpoint to retrieve analysis log (legacy JSON)"""
    log_data = load_log()
    return jsonify(log_data)

@app.route('/api/get_analysis_history')
def get_analysis_history_api():
    """API endpoint to retrieve analysis history from database"""
    try:
        history = get_analysis_history()
        return jsonify({'success': True, 'data': history})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/review_dat_files/<int:analysis_id>')
def review_dat_files(analysis_id):
    """API endpoint to review DAT files from a historical analysis"""
    try:
        # Get the analysis record
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT so_number, folder_path, dat_files
            FROM analysis_results 
            WHERE id = ?
        ''', (analysis_id,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            return jsonify({'success': False, 'error': 'Analysis record not found'})
        
        so_number, folder_path, dat_files_json = result
        dat_files = json.loads(dat_files_json) if dat_files_json else []
        
        # If folder_path is empty (old records), try to find the folder
        if not folder_path:
            plots_result = find_performance_plots(so_number)
            if not plots_result['success']:
                return jsonify({'success': False, 'error': f'Cannot find performance plots for SO {so_number}'})
            folder_path = plots_result['folder_path']
            dat_files = plots_result['plot_files']
        
        # Store in session for the Automation1 workflow
        session['current_folder_path'] = folder_path
        session['current_so_number'] = so_number
        
        return jsonify({
            'success': True,
            'so_number': so_number,
            'folder_path': folder_path,
            'dat_files': dat_files,
            'message': f'Ready to review DAT files for SO {so_number}'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/clear_database', methods=['POST'])
def clear_database():
    """API endpoint to clear all analysis results from database and JSON log"""
    try:
        # Clear database
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        # Get count before clearing
        cursor.execute('SELECT COUNT(*) FROM analysis_results')
        db_count = cursor.fetchone()[0]
        
        # Clear all records
        cursor.execute('DELETE FROM analysis_results')
        conn.commit()
        conn.close()
        
        print(f"Cleared {db_count} analysis results from database")
        
        # Clear JSON log file
        json_count = 0
        if os.path.exists(LOG_FILE):
            try:
                with open(LOG_FILE, 'r') as f:
                    log_data = json.load(f)
                    json_count = len(log_data)
            except:
                json_count = 0
            
            # Clear the JSON file by writing empty array
            with open(LOG_FILE, 'w') as f:
                json.dump([], f)
            
            print(f"Cleared {json_count} entries from JSON log file")
        
        total_cleared = db_count + json_count
        message = f'Successfully cleared {db_count} database records and {json_count} JSON log entries'
        
        return jsonify({
            'success': True, 
            'message': message
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/add_comment/<int:analysis_id>', methods=['POST'])
def add_comment_endpoint(analysis_id):
    """API endpoint to add a follow-up comment to an analysis"""
    try:
        data = request.get_json()
        comment_text = data.get('comment', '').strip()
        commenter_name = data.get('name', '').strip()
        
        if not comment_text:
            return jsonify({'success': False, 'error': 'Comment text is required'})
        
        if not commenter_name:
            return jsonify({'success': False, 'error': 'Name is required'})
        
        timestamp = add_analysis_comment(analysis_id, comment_text, commenter_name)
        
        return jsonify({
            'success': True,
            'message': 'Comment added successfully',
            'timestamp': timestamp
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/review_workflow/<int:analysis_id>', methods=['POST'])
def review_workflow(analysis_id):
    """Complete review workflow: fetch SO from DB, find folder, upload files, open Studio"""
    try:
        # Get analysis record from database
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        cursor.execute('SELECT so_number FROM analysis_results WHERE id = ?', (analysis_id,))
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            return jsonify({'success': False, 'error': f'Analysis record {analysis_id} not found'})
        
        so_number = result[0]
        print(f"Review workflow: Starting for SO {so_number} (Analysis ID: {analysis_id})")
        
        # Step 1: Find the SO folder (same logic as main workflow)
        print(f"Step 1: Searching for SO {so_number} folder...")
        search_result = find_performance_plots(so_number)
        
        if not search_result or not search_result.get('success'):
            return jsonify({
                'success': False, 
                'error': f'No folder found for SO number {so_number}. Please verify the SO number exists on the network drive.'
            })
        
        folder_path = search_result['folder_path']
        dat_files = search_result['plot_files']  # These are actually the DAT files
        
        print(f"Step 1: Found folder: {folder_path}")
        print(f"Step 2: Found {len(dat_files)} DAT files: {dat_files}")
        
        # Step 2: Store in session for cleanup later
        session['current_folder_path'] = folder_path
        session['dat_files'] = dat_files
        
        # Step 3: Store files for download
        print(f"Step 3: Preparing DAT files for download...")
        # Files are now stored in session, ready for ZIP download
        
        return jsonify({
            'success': True,
            'so_number': so_number,
            'message': f'Found {len(dat_files)} DAT files ready for download',
            'file_count': len(dat_files)
        })
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/get_file_paths', methods=['POST'])
def get_file_paths():
    """API endpoint to get file paths for bridge client"""
    try:
        # Get the folder path and files from session (set by main workflow)
        folder_path = session.get('current_folder_path')
        dat_files = session.get('dat_files', [])
        
        if not folder_path:
            return jsonify({
                'success': False, 
                'error': 'No folder path in session. Please search for SO number first.'
            })
        
        if not dat_files:
            return jsonify({
                'success': False,
                'error': 'No DAT files found in session.'
            })
        
        # Build full file paths
        file_paths = []
        for dat_file in dat_files:
            full_path = os.path.join(folder_path, dat_file)
            # Convert to forward slashes for consistency
            full_path = full_path.replace('\\', '/')
            file_paths.append(full_path)
        
        return jsonify({
            'success': True,
            'folder_path': folder_path,
            'dat_files': dat_files,
            'file_paths': file_paths,
            'message': f'Found {len(dat_files)} DAT files ready for upload'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/get_bridge_launcher', methods=['GET'])
def get_bridge_launcher():
    """Serve the bridge launcher batch file"""
    try:
        # Create the auto-launcher content
        launcher_content = f'''@echo off
REM Automation1 Bridge Auto-Launcher
REM This script checks and starts the bridge service if needed

echo.
echo ===============================================
echo    Automation1 Bridge Auto-Launcher
echo ===============================================
echo.

echo Checking if bridge service is running...

REM Check if bridge is already running using curl
curl -s http://localhost:8080/health >nul 2>&1
if %errorlevel% == 0 (
    echo ✅ Bridge service is already running
    echo 🌐 Available at: http://localhost:8080
    echo.
    echo You can now use the web application!
    timeout /t 5 >nul
    exit /b 0
)

echo 🚀 Bridge service not running - starting it now...

REM Check if bridge is installed
if not exist "C:\\Automation1_Bridge\\start_bridge.bat" (
    echo.
    echo ❌ Bridge service not installed!
    echo Please run install_bridge.bat first to install the bridge service.
    echo.
    pause
    exit /b 1
)

echo 📁 Starting bridge service using conda environment...
start "Automation1 Bridge Service" "C:\\Automation1_Bridge\\start_bridge.bat"

echo ⏳ Waiting for bridge service to start...
timeout /t 8 >nul

REM Verify service started
echo 🔍 Checking if bridge service started...
curl -s http://localhost:8080/health >nul 2>&1
if %errorlevel% == 0 (
    echo.
    echo ✅ SUCCESS! Bridge service started successfully!
    echo 🌐 Available at: http://localhost:8080
    echo 🎉 You can now use the web application!
    echo.
) else (
    echo.
    echo ⚠️ Bridge service may still be starting...
    echo 🔍 Check the "Automation1 Bridge Service" window for status
    echo 💡 If you see errors, try running install_bridge.bat again
    echo.
)

echo Press any key to close this window...
pause >nul
'''
        
        # Return as direct response to avoid tempfile issues
        from flask import Response
        return Response(
            launcher_content,
            mimetype='application/octet-stream',
            headers={
                'Content-Disposition': 'attachment; filename=auto_launch_bridge.bat'
            }
        )
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/get_bridge_installer', methods=['GET'])
def get_bridge_installer():
    """Serve the bridge installer batch file"""
    try:
        # Read the installer file
        installer_path = os.path.join(os.path.dirname(__file__), 'enhanced_install_bridge.bat')
        
        if os.path.exists(installer_path):
            return send_file(
                installer_path,
                as_attachment=True,
                download_name='install_bridge.bat',
                mimetype='application/octet-stream'
            )
        else:
            return jsonify({
                'success': False, 
                'error': 'Bridge installer not found on server'
            }), 404
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/bridge-status')
def bridge_status_page():
    """Serve a simple page to help users check bridge status"""
    html_content = '''
<!DOCTYPE html>
<html>
<head>
    <title>Automation1 Bridge Status</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
</head>
<body>
    <div class="container mt-5">
        <div class="row justify-content-center">
            <div class="col-md-8">
                <div class="card">
                    <div class="card-header">
                        <h4><i class="fas fa-bridge me-2"></i>Automation1 Bridge Status</h4>
                    </div>
                    <div class="card-body">
                        <div id="status-display">
                            <div class="text-center">
                                <div class="spinner-border text-primary" role="status">
                                    <span class="visually-hidden">Checking...</span>
                                </div>
                                <p class="mt-2">Checking bridge status...</p>
                            </div>
                        </div>
                        
                        <div class="mt-4">
                            <button class="btn btn-primary me-2" onclick="checkStatus()">
                                <i class="fas fa-refresh me-1"></i>Recheck Status
                            </button>
                            <a href="/" class="btn btn-outline-secondary">
                                <i class="fas fa-arrow-left me-1"></i>Back to Main App
                            </a>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        async function checkStatus() {
            const statusDiv = document.getElementById('status-display');
            statusDiv.innerHTML = `
                <div class="text-center">
                    <div class="spinner-border text-primary" role="status">
                        <span class="visually-hidden">Checking...</span>
                    </div>
                    <p class="mt-2">Checking bridge status...</p>
                </div>
            `;
            
            try {
                const response = await fetch('http://localhost:8080/health');
                const data = await response.json();
                
                statusDiv.innerHTML = `
                    <div class="alert alert-success">
                        <h5><i class="fas fa-check-circle me-2"></i>Bridge Service Running!</h5>
                        <p class="mb-2"><strong>Status:</strong> ${data.status}</p>
                        <p class="mb-2"><strong>Automation1 API:</strong> ${data.automation1_available ? '✅ Available' : '❌ Not Available'}</p>
                        <p class="mb-0"><strong>GUI Automation:</strong> ${data.gui_automation_available ? '✅ Available' : '❌ Not Available'}</p>
                    </div>
                `;
            } catch (error) {
                statusDiv.innerHTML = `
                    <div class="alert alert-danger">
                        <h5><i class="fas fa-exclamation-triangle me-2"></i>Bridge Service Not Running</h5>
                        <p class="mb-3">The bridge service is not accessible at http://localhost:8080</p>
                        <div class="d-grid gap-2">
                            <a href="/api/get_bridge_launcher" class="btn btn-primary">
                                <i class="fas fa-download me-1"></i>Download Auto-Launcher
                            </a>
                            <a href="/api/get_bridge_installer" class="btn btn-outline-primary">
                                <i class="fas fa-download me-1"></i>Download Full Installer
                            </a>
                        </div>
                    </div>
                `;
            }
        }
        
        // Check status on page load
        checkStatus();
    </script>
</body>
</html>
    '''
    
    return html_content

@app.route('/api/get_stability_results', methods=['GET', 'POST'])
def get_stability_results():
    """API endpoint to get stability analysis results from log files"""
    try:
        # Get the folder path from session - we need to go up one level from Performance Analysis
        performance_folder = session.get('current_folder_path')
        if not performance_folder:
            return jsonify({'success': False, 'error': 'No folder path available. Please search for results first.'})
        
        # Go up one level to find the log files (parent of Performance Analysis folder)
        parent_folder = os.path.dirname(performance_folder)
        print(f"Looking for log files in: {parent_folder}")
        
        # Find all .log files in the parent folder
        log_files = glob.glob(os.path.join(parent_folder, '*.log'))
        
        if not log_files:
            return jsonify({'success': False, 'error': 'No log files found in the parent folder.'})
        
        print(f"Found {len(log_files)} log files")
        
        # Parse each log file for stability analysis data
        results = []
        for log_file_path in log_files:
            try:
                stability_data = parse_stability_analysis(log_file_path)
                if stability_data:
                    results.append({
                        'filename': os.path.basename(log_file_path),
                        'filepath': log_file_path,
                        'stability_data': stability_data
                    })
                    print(f"Parsed: {os.path.basename(log_file_path)}")
            except Exception as e:
                print(f"Error parsing {log_file_path}: {str(e)}")
        
        if not results:
            return jsonify({'success': False, 'error': 'No stability analysis data found in log files.'})
        
        # Get SO number
        so_number = session.get('current_so_number', 'Unknown')
        
        return jsonify({
            'success': True,
            'so_number': so_number,
            'parent_folder': parent_folder,
            'performance_folder': performance_folder,
            'results': results,
            'result_count': len(results)
        })
        
    except Exception as e:
        print(f"Error in get_stability_results: {str(e)}")
        return jsonify({'success': False, 'error': f'Results error: {str(e)}'})

def parse_stability_analysis(log_file_path):
    """Parse a log file to extract stability analysis report data"""
    try:
        with open(log_file_path, 'r', encoding='utf-8') as file:
            content = file.read()
        
        # Look for the stability analysis report section
        start_marker = "STABILITY ANALYSIS REPORT"
        if start_marker not in content:
            return None
        
        # Extract the section between the markers
        start_idx = content.find(start_marker)
        if start_idx == -1:
            return None
        
        # Find the end of the report (next section or end of file)
        report_section = content[start_idx:]
        
        # Parse the different analysis sections
        stability_data = {}
        
        # Parse Feedforward Analysis
        feedforward_match = extract_section_data(report_section, "FEEDFORWARD ANALYSIS")
        if feedforward_match:
            stability_data['feedforward'] = feedforward_match
        
        # Parse Crossover Frequency Analysis
        crossover_match = extract_section_data(report_section, "CROSSOVER FREQUENCY ANALYSIS")
        if crossover_match:
            stability_data['crossover'] = crossover_match
        
        # Parse Phase Margin Analysis
        phase_match = extract_section_data(report_section, "PHASE MARGIN ANALYSIS")
        if phase_match:
            stability_data['phase_margin'] = phase_match
        
        # Parse Gain Margin Analysis
        gain_match = extract_section_data(report_section, "GAIN MARGIN ANALYSIS")
        if gain_match:
            stability_data['gain_margin'] = gain_match
        
        # Parse Sensitivity Analysis
        sensitivity_match = extract_section_data(report_section, "SENSITIVITY ANALYSIS")
        if sensitivity_match:
            stability_data['sensitivity'] = sensitivity_match
        
        return stability_data if stability_data else None
        
    except Exception as e:
        print(f"Error parsing log file {log_file_path}: {str(e)}")
        return None

def extract_section_data(content, section_name):
    """Extract data from a specific analysis section"""
    import re
    
    # Find the section
    section_pattern = f"{section_name}:(.*?)(?=📐|📊|🎯|$)"
    match = re.search(section_pattern, content, re.DOTALL)
    
    if not match:
        return None
    
    section_text = match.group(1).strip()
    
    # Extract numeric values and descriptions
    data = {}
    
    # Common patterns for different value types
    patterns = {
        'center_frequency': r'Center Frequency:\s*([\d.]+)\s*Hz',
        'center_magnitude': r'Center Magnitude Difference:\s*([-\d.]+)\s*dB',
        'slope_difference': r'Slope Difference:\s*([\d.]+)\s*dB/decade',
        'current_value': r'Current Value:\s*([\d.]+)(?:\s*Hz|\s*°|\s*dB)?(?:\s*@\s*([\d.]+)\s*Hz)?',
        'target_range': r'Target Range:\s*([\d.-]+)(?:\s*Hz|\s*°|\s*dB)?',
        'target_value': r'Target Value:\s*([\d.]+)(?:\s*Hz|\s*°|\s*dB)?',
        'maximum_limit': r'Maximum Limit:\s*([\d.]+)(?:\s*Hz|\s*°|\s*dB)?'
    }
    
    for key, pattern in patterns.items():
        match = re.search(pattern, section_text)
        if match:
            if len(match.groups()) > 1 and match.group(2):
                # Handle values with frequency reference (e.g., "33.1° @ 84.6 Hz")
                data[key] = f"{match.group(1)} @ {match.group(2)} Hz"
            else:
                data[key] = match.group(1)
    
    return data if data else None

@app.route('/api/get_dat_files_for_download', methods=['POST'])
def get_dat_files_for_download():
    """API endpoint to get DAT file information for local copying"""
    try:
        # Get the folder path from session
        performance_folder = session.get('current_folder_path')
        if not performance_folder:
            return jsonify({'success': False, 'error': 'No folder path available. Please search for results first.'})
        
        print(f"Looking for DAT files in: {performance_folder}")
        
        # Find all DAT files in the Performance Analysis folder
        dat_files = glob.glob(os.path.join(performance_folder, '*.dat'))
        
        if not dat_files:
            return jsonify({'success': False, 'error': 'No DAT files found in the Performance Analysis folder.'})
        
        print(f"Found {len(dat_files)} DAT files for download")
        
        # Prepare file information
        file_info = []
        for dat_file_path in dat_files:
            if os.path.exists(dat_file_path):
                file_info.append({
                    'name': os.path.basename(dat_file_path),
                    'path': dat_file_path,
                    'size': os.path.getsize(dat_file_path)
                })
                print(f"Available for download: {os.path.basename(dat_file_path)}")
        
        # Get SO number
        so_number = session.get('current_so_number', 'Unknown')
        
        return jsonify({
            'success': True,
            'so_number': so_number,
            'folder_path': performance_folder,
            'files': file_info,
            'file_count': len(file_info)
        })
        
    except Exception as e:
        print(f"Error in get_dat_files_for_download: {str(e)}")
        return jsonify({'success': False, 'error': f'File info error: {str(e)}'})

@app.route('/api/get_dat_files_info', methods=['POST'])
def get_dat_files_info():
    """API endpoint to get DAT file folder path for clipboard copying"""
    try:
        # Get the folder path from session
        performance_folder = session.get('current_folder_path')
        if not performance_folder:
            return jsonify({'success': False, 'error': 'No folder path available. Please search for results first.'})
        
        print(f"Providing folder path for clipboard: {performance_folder}")
        
        # Find all DAT files in the Performance Analysis folder
        dat_files = glob.glob(os.path.join(performance_folder, '*.dat'))
        
        if not dat_files:
            return jsonify({'success': False, 'error': 'No DAT files found in the Performance Analysis folder.'})
        
        # Get SO number
        so_number = session.get('current_so_number', 'Unknown')
        
        return jsonify({
            'success': True,
            'so_number': so_number,
            'folder_path': performance_folder,
            'file_count': len(dat_files),
            'file_names': [os.path.basename(f) for f in dat_files]
        })
        
    except Exception as e:
        print(f"Error in get_dat_files_info: {str(e)}")
        return jsonify({'success': False, 'error': f'Folder info error: {str(e)}'})

@app.route('/api/get_html_plots', methods=['POST'])
def get_html_plots():
    """API endpoint to get HTML plot files from Performance Analysis folder"""
    try:
        # Get the folder path from session
        performance_folder = session.get('current_folder_path')
        if not performance_folder:
            return jsonify({'success': False, 'error': 'No folder path available. Please search for results first.'})
        
        print(f"Looking for HTML plot files in: {performance_folder}")
        
        # Find all HTML files in the Performance Analysis folder
        html_files = glob.glob(os.path.join(performance_folder, '*.html'))
        
        if not html_files:
            print("No HTML plot files found")
            return jsonify({'success': False, 'error': 'No HTML plot files found in the Performance Analysis folder.'})
        
        print(f"Found {len(html_files)} HTML plot files")
        
        # Get just the filenames
        html_filenames = [os.path.basename(f) for f in html_files]
        
        # Store the full paths in session for serving
        session['html_plot_files'] = {os.path.basename(f): f for f in html_files}
        
        # Get SO number
        so_number = session.get('current_so_number', 'Unknown')
        
        return jsonify({
            'success': True,
            'so_number': so_number,
            'folder_path': performance_folder,
            'html_files': html_filenames,
            'file_count': len(html_filenames)
        })
        
    except Exception as e:
        print(f"Error in get_html_plots: {str(e)}")
        return jsonify({'success': False, 'error': f'HTML plots error: {str(e)}'})

@app.route('/plots/<filename>')
def serve_plot(filename):
    """Serve HTML plot files"""
    try:
        # Get the stored file paths from session
        html_plot_files = session.get('html_plot_files', {})
        
        if filename not in html_plot_files:
            return "Plot file not found or session expired", 404
        
        file_path = html_plot_files[filename]
        
        # Security check - ensure the file is within the expected network drive path
        if not file_path.startswith(NETWORK_DRIVE_PATH):
            return "Access denied", 403
        
        # Check if file exists
        if not os.path.exists(file_path):
            return "File not found", 404
        
        # Serve the HTML file
        directory = os.path.dirname(file_path)
        return send_from_directory(directory, filename)
        
    except Exception as e:
        print(f"Error serving plot {filename}: {str(e)}")
        return f"Error serving plot: {str(e)}", 500

@app.route('/api/download_dat_file')
def download_dat_file():
    """API endpoint to download a specific DAT file"""
    try:
        file_path = request.args.get('file')
        if not file_path:
            return jsonify({'error': 'No file path provided'}), 400
        
        # Security check - ensure the file is within the expected network drive path
        if not file_path.startswith(NETWORK_DRIVE_PATH):
            return jsonify({'error': 'Access denied - file not in authorized location'}), 403
        
        # Check if file exists
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        # Check if it's a DAT file
        if not file_path.lower().endswith('.dat'):
            return jsonify({'error': 'Only DAT files are allowed'}), 403
        
        print(f"Serving DAT file: {file_path}")
        
        # Send the file
        directory = os.path.dirname(file_path)
        filename = os.path.basename(file_path)
        
        return send_from_directory(directory, filename, as_attachment=True)
        
    except Exception as e:
        print(f"Error downloading DAT file: {str(e)}")
        return jsonify({'error': f'Download error: {str(e)}'}), 500

# =============================================================================
# DEPARTMENTAL WORKFLOW API ENDPOINTS
# =============================================================================

@app.route('/api/submit_for_review', methods=['POST'])
def submit_for_review():
    """API endpoint for Metrology to submit SO for Systems Checkout review"""
    try:
        data = request.get_json()
        so_number = data.get('so_number', '').strip()
        tech_name = data.get('tech_name', '').strip()
        metrology_comments = data.get('comments', '').strip()
        
        if not so_number or len(so_number) != 6 or not so_number.isdigit():
            return jsonify({'success': False, 'error': 'Invalid SO number. Please enter exactly 6 digits.'})
        
        if not tech_name:
            return jsonify({'success': False, 'error': 'Technician name is required.'})
        
        # Check if SO already exists in pending reviews
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id FROM pending_reviews WHERE so_number = ?', (so_number,))
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'error': f'SO {so_number} is already in the pending review queue.'})
        
        # Find the SO folder and analyze it
        print(f"Searching for SO {so_number} folder...")
        folder_result = find_so_folder(so_number)
        
        if not folder_result['success']:
            conn.close()
            return jsonify({'success': False, 'error': folder_result['error']})
        
        folder_path = folder_result['folder_path']
        performance_folder = folder_result['performance_folder']
        
        # Get DAT files
        dat_files = []
        if os.path.exists(performance_folder):
            for file in os.listdir(performance_folder):
                if file.lower().endswith('.dat'):
                    dat_files.append(file)
        
        # Get HTML files
        html_files = []
        if os.path.exists(performance_folder):
            for file in os.listdir(performance_folder):
                if file.lower().endswith('.html'):
                    html_files.append(file)
        
        # Get stability results from log files
        stability_results = []
        parent_folder = os.path.dirname(performance_folder)
        if os.path.exists(parent_folder):
            for file in os.listdir(parent_folder):
                if file.lower().endswith('.log'):
                    log_file_path = os.path.join(parent_folder, file)
                    parsed_data = parse_stability_analysis(log_file_path)
                    if parsed_data:
                        stability_results.append({
                            'filename': file,
                            'stability_data': parsed_data
                        })
        
        # Insert into pending_reviews table
        cursor.execute('''
            INSERT INTO pending_reviews 
            (so_number, metrology_comments, folder_path, dat_files, html_files, stability_results, submitted_by, technician_name)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            so_number,
            metrology_comments,
            folder_path,
            json.dumps(dat_files),
            json.dumps(html_files),
            json.dumps(stability_results),
            'Metrology',
            tech_name
        ))
        
        conn.commit()
        pending_id = cursor.lastrowid
        conn.close()
        
        # Send email notification to Systems Checkout Supervisor
        email_result = send_email_notification(so_number, metrology_comments)
        
        print(f"SO {so_number} submitted for review (ID: {pending_id})")
        if email_result['success']:
            print(f"Email notification sent for SO {so_number}")
        else:
            print(f"Email notification failed for SO {so_number}: {email_result['error']}")
        
        return jsonify({
            'success': True,
            'message': f'SO {so_number} submitted for Systems Checkout review',
            'pending_id': pending_id
        })
        
    except Exception as e:
        print(f"Error in submit_for_review: {str(e)}")
        return jsonify({'success': False, 'error': f'Submission error: {str(e)}'})

@app.route('/api/get_pending_reviews', methods=['GET'])
def get_pending_reviews():
    """API endpoint to get list of pending reviews for Systems Checkout Supervisor"""
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT so_number, metrology_comments, submitted_by, submitted_at
            FROM pending_reviews 
            ORDER BY submitted_at DESC
        ''')
        
        pending_reviews = []
        for row in cursor.fetchall():
            pending_reviews.append({
                'so_number': row[0],
                'metrology_comments': row[1],
                'submitted_by': row[2],
                'submitted_at': row[3]
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'pending_reviews': pending_reviews
        })
        
    except Exception as e:
        print(f"Error in get_pending_reviews: {str(e)}")
        return jsonify({'success': False, 'error': f'Error loading pending reviews: {str(e)}'})

@app.route('/api/review_pending_so/<so_number>', methods=['POST'])
def review_pending_so(so_number):
    """API endpoint for Systems Checkout Supervisor to review a specific pending SO"""
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        # Get pending review data
        cursor.execute('''
            SELECT so_number, metrology_comments, folder_path, dat_files, html_files, stability_results
            FROM pending_reviews 
            WHERE so_number = ?
        ''', (so_number,))
        
        row = cursor.fetchone()
        if not row:
            conn.close()
            return jsonify({'success': False, 'error': f'SO {so_number} not found in pending reviews'})
        
        # Parse JSON data
        dat_files = json.loads(row[3]) if row[3] else []
        html_files = json.loads(row[4]) if row[4] else []
        stability_results = json.loads(row[5]) if row[5] else []
        
        conn.close()
        
        # Store current folder path in session for HTML plot serving
        performance_folder = os.path.join(row[2], 'EngOnly', f'SO_{so_number}', 'Performance Analysis')
        session['current_folder_path'] = performance_folder
        
        return jsonify({
            'success': True,
            'so_number': so_number,
            'metrology_comments': row[1],
            'folder_path': row[2],
            'dat_files': dat_files,
            'html_files': html_files,
            'stability_results': stability_results
        })
        
    except Exception as e:
        print(f"Error in review_pending_so: {str(e)}")
        return jsonify({'success': False, 'error': f'Review error: {str(e)}'})

@app.route('/api/submit_supervisor_decision', methods=['POST'])
def submit_supervisor_decision():
    """API endpoint for Systems Checkout Supervisor to submit their decision"""
    try:
        data = request.get_json()
        so_number = data.get('so_number', '').strip()
        acceptable = data.get('acceptable', False)
        reason = data.get('reason', '').strip()
        comments = data.get('comments', '').strip()
        
        if not so_number:
            return jsonify({'success': False, 'error': 'SO number is required'})
        
        if not acceptable and not reason:
            return jsonify({'success': False, 'error': 'Reason is required when rejecting results'})
        
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        # Get pending review data
        cursor.execute('''
            SELECT metrology_comments, folder_path, dat_files, html_files, stability_results
            FROM pending_reviews 
            WHERE so_number = ?
        ''', (so_number,))
        
        pending_row = cursor.fetchone()
        if not pending_row:
            conn.close()
            return jsonify({'success': False, 'error': f'SO {so_number} not found in pending reviews'})
        
        # Create timestamp
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Insert into analysis_results table
        cursor.execute('''
            INSERT INTO analysis_results 
            (so_number, timestamp, acceptable, reason, comments, folder_path, dat_files, 
             metrology_comments, workflow_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            so_number,
            timestamp,
            acceptable,
            reason,
            comments,
            pending_row[1],  # folder_path
            pending_row[2],  # dat_files
            pending_row[0],  # metrology_comments
            'completed'
        ))
        
        analysis_id = cursor.lastrowid
        
        # Remove from pending_reviews table
        cursor.execute('DELETE FROM pending_reviews WHERE so_number = ?', (so_number,))
        
        conn.commit()
        conn.close()
        
        # Also log to JSON file for backward compatibility
        log_entry = {
            'so_number': so_number,
            'timestamp': timestamp,
            'acceptable': acceptable,
            'reason': reason,
            'comments': comments,
            'metrology_comments': pending_row[0],
            'workflow_type': 'departmental'
        }
        
        log_to_json(log_entry)
        
        print(f"Supervisor decision submitted for SO {so_number}: {'Approved' if acceptable else 'Rejected'}")
        
        return jsonify({
            'success': True,
            'message': f'Decision submitted for SO {so_number}',
            'analysis_id': analysis_id,
            'status': 'approved' if acceptable else 'rejected'
        })
        
    except Exception as e:
        print(f"Error in submit_supervisor_decision: {str(e)}")
        return jsonify({'success': False, 'error': f'Decision submission error: {str(e)}'})

# =============================================================================
# EMAIL NOTIFICATION FUNCTIONS
# =============================================================================

def get_network_ip():
    """Get the actual network IP address for email links"""
    try:
        # Create a socket and connect to a remote address to get local IP
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))  # Connect to Google DNS
            return s.getsockname()[0]
    except Exception:
        # Fallback to most recent known working IP
        return '10.1.253.59'

def send_email_notification(so_number, metrology_comments=''):
    """Send email notification to Systems Checkout Supervisor"""
    try:
        if not EMAIL_NOTIFICATIONS_ENABLED:
            print("Email notifications disabled in config")
            return {'success': True, 'message': 'Email notifications disabled'}
        
        if not GOOGLE_APPS_SCRIPT_WEBHOOK_URL:
            print("Google Apps Script webhook URL not configured")
            return {'success': False, 'error': 'Webhook URL not configured'}
        
        # Prepare the webhook payload
        # Use actual network IP instead of 0.0.0.0 for email links
        actual_host = get_network_ip() if HOST == '0.0.0.0' else HOST
        payload = {
            'so_number': so_number,
            'metrology_comments': metrology_comments,
            'supervisor_email': SUPERVISOR_EMAIL,
            'supervisor_cc': SUPERVISOR_CC if 'SUPERVISOR_CC' in globals() else '',
            'supervisor_bcc': SUPERVISOR_BCC if 'SUPERVISOR_BCC' in globals() else '',
            'submitted_at': datetime.now().isoformat(),
            'server_url': f'http://{actual_host}:{PORT}'
        }
        
        print(f"Sending email notification for SO {so_number}...")
        
        # Send POST request to Google Apps Script webhook
        response = requests.post(
            GOOGLE_APPS_SCRIPT_WEBHOOK_URL,
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get('success'):
                print(f"Email notification sent successfully for SO {so_number}")
                return {'success': True, 'message': 'Email sent successfully'}
            else:
                print(f"Email webhook returned error: {result.get('error')}")
                return {'success': False, 'error': result.get('error', 'Unknown webhook error')}
        else:
            print(f"Email webhook HTTP error: {response.status_code}")
            return {'success': False, 'error': f'HTTP {response.status_code}: {response.text}'}
            
    except requests.exceptions.Timeout:
        error_msg = "Email notification timeout - webhook took too long to respond"
        print(error_msg)
        return {'success': False, 'error': error_msg}
    except requests.exceptions.RequestException as e:
        error_msg = f"Email notification network error: {str(e)}"
        print(error_msg)
        return {'success': False, 'error': error_msg}
    except Exception as e:
        error_msg = f"Email notification error: {str(e)}"
        print(error_msg)
        return {'success': False, 'error': error_msg}

# Helper function to find SO folder (reuse existing logic)
def find_so_folder(so_number):
    """Find the SO folder on the network drive"""
    try:
        # Search for folder starting with SO number
        search_pattern = os.path.join(NETWORK_DRIVE_PATH, f"{so_number}*")
        print(f"Searching for folders matching: {search_pattern}")
        
        matching_folders = glob.glob(search_pattern)
        
        if not matching_folders:
            return {
                'success': False, 
                'error': f'No folder found starting with SO number {so_number}. Please verify the SO number and try again.'
            }
        
        # Use the first matching folder
        main_folder = matching_folders[0]
        print(f"Found main folder: {main_folder}")
        
        # Look for EngOnly folder
        engonly_folder = os.path.join(main_folder, 'EngOnly')
        if not os.path.exists(engonly_folder):
            return {
                'success': False,
                'error': f'EngOnly folder not found in {os.path.basename(main_folder)}'
            }
        
        # Look for SO_xxxxxx folder
        so_folder_pattern = os.path.join(engonly_folder, f"SO_{so_number}*")
        so_folders = glob.glob(so_folder_pattern)
        
        if not so_folders:
            return {
                'success': False,
                'error': f'SO_{so_number} folder not found in EngOnly directory'
            }
        
        so_folder = so_folders[0]
        print(f"Found SO folder: {so_folder}")
        
        # Look for Performance Analysis folder
        performance_folder = os.path.join(so_folder, 'Performance Analysis')
        if not os.path.exists(performance_folder):
            return {
                'success': False,
                'error': f'Performance Analysis folder not found in {os.path.basename(so_folder)}'
            }
        
        print(f"Found Performance Analysis folder: {performance_folder}")
        
        return {
            'success': True,
            'folder_path': main_folder,
            'performance_folder': performance_folder
        }
        
    except Exception as e:
        return {
            'success': False,
            'error': f'Error searching for SO folder: {str(e)}'
        }

def automate_automation1_workflow(folder_path, dat_files):
    """Main automation workflow for Automation1 Studio"""
    import subprocess
    import time
    
    try:
        # Step 1: Upload files to controller
        print("Step 1: Uploading files to controller...")
        try:
            print("Step 1a: Importing automation1...")
            import automation1 as a1
            print("Step 1a: automation1 imported successfully")
            
            print("Step 1b: Connecting to controller...")
            controller = a1.Controller.connect()
            print("Step 1b: Controller connection established")
            print(f"Controller Name: {controller.name}")

            # Debug: Inspect the ControllerFiles object
            print("Step 1b: Inspecting controller.files object...")
            print(f"Type: {type(controller.files)}")
            print(f"All attributes: {dir(controller.files)}")
            
            # Show only methods (callable attributes)
            methods = [attr for attr in dir(controller.files) if callable(getattr(controller.files, attr)) and not attr.startswith('_')]
            print(f"Available methods: {methods}")
            
            # Try to get help/docstring for each method
            for method in methods:
                try:
                    method_obj = getattr(controller.files, method)
                    print(f"Method '{method}': {method_obj.__doc__}")
                except:
                    print(f"Method '{method}': No documentation available")

            uploaded_files = []
            print(f"Step 1c: Found {len(dat_files)} DAT files to upload: {dat_files}")
            
            for i, dat_file in enumerate(dat_files):
                full_path = os.path.join(folder_path, dat_file)
                print(f"Step 1c: Uploading file {i+1}/{len(dat_files)}: {dat_file}")
                print(f"Step 1c: Full path: {full_path}")
                
                # Convert UNC path to O: drive format like your working example
                # Convert \\aerofile\Files\USA\Order Information\... to O:/...
                if full_path.startswith('\\\\aerofile\\Files\\USA\\Order Information\\'):
                    # Remove the UNC prefix and replace with O:/
                    relative_path = full_path.replace('\\\\aerofile\\Files\\USA\\Order Information\\', '')
                    o_drive_path = f"O:/{relative_path}".replace('\\', '/')
                else:
                    # If it's already in a different format, try to use it as-is but fix slashes
                    o_drive_path = full_path.replace('\\', '/')
                
                print(f"Step 1c: Converted path: {o_drive_path}")
                
                # Since upload method is not available in this environment, use write_bytes
                try:
                    print(f"Step 1c: Reading file content from {o_drive_path}...")
                    with open(o_drive_path, 'rb') as f:
                        file_content = f.read()
                    print(f"Step 1c: Read {len(file_content)} bytes from {dat_file}")
                    
                    print(f"Step 1c: Writing to controller using write_bytes('{dat_file}', file_content)...")
                    controller.files.write_bytes(dat_file, file_content)
                    uploaded_files.append(dat_file)
                    print(f"Step 1c: Successfully uploaded: {dat_file}")
                except FileNotFoundError:
                    raise Exception(f"File not found: {o_drive_path}. Make sure the O: drive is mapped correctly.")
                except Exception as upload_error:
                    print(f"Step 1c: Upload failed for {dat_file}: {upload_error}")
                    raise Exception(f"Upload failed for {dat_file}: {upload_error}")
            
            print(f"Step 1: Upload completed successfully. Uploaded {len(uploaded_files)} files")
                
        except ImportError:
            print("Step 1: ImportError - automation1 not available")
            return {'success': False, 'error': 'Automation1 Python API not available. Please install the Automation1 SDK and ensure it is in your Python path.'}
        except Exception as e:
            print(f"Step 1: Upload failed with error: {str(e)}")
            return {'success': False, 'error': f'Failed to upload files to controller: {str(e)}'}
        
        # Step 2: Launch or find Automation1 Studio
        print("Step 2: Managing Automation1 Studio...")
        try:
            # Check if Studio is already running
            studio_running = is_automation1_studio_running()
            studio_was_already_running = studio_running
            
            if not studio_running:
                studio_exe = get_latest_automation1_studio()
                subprocess.Popen([studio_exe])
                time.sleep(5)  # Wait for startup
                
        except Exception as e:
            # Clean up uploaded files before returning error
            cleanup_uploaded_files(controller, uploaded_files)
            return {'success': False, 'error': f'Failed to launch Automation1 Studio: {str(e)}'}
        
        # Step 3: Launch Studio and provide user instructions
        print("Step 3: Launching Automation1 Studio...")
        try:
            # Wait for Studio to be ready
            print("Step 3a: Waiting for Automation1 Studio window...")
            studio_window = wait_for_automation1_window()
            print("Step 3a: Studio window found successfully")
            
            print("Step 3: Studio is now open and ready")
                
        except Exception as e:
            print(f"Step 3: Failed to launch/find Studio: {str(e)}")
            cleanup_uploaded_files(controller, uploaded_files)
            return {'success': False, 'error': f'Failed to launch Automation1 Studio: {str(e)}'}
        
        # Don't cleanup files yet - user needs to view them and submit analysis first
        print("Step 4: Files ready for viewing in Studio - will cleanup after analysis submission")
        
        return {
            'success': True,
            'message': f'DAT files uploaded successfully! Automation1 Studio is now open.',
            'instructions': {
                'files_uploaded': uploaded_files,
                'next_steps': [
                    '1. In Automation1 Studio, connect to your controller if not already connected',
                    '2. Navigate to Controller Files in the left sidebar',
                    '3. Double-click each DAT file to open it in Data Visualizer',
                    '4. Select "Data Visualizer - Visualize" when prompted',
                    '5. Analyze the performance plots',
                    '6. Submit your analysis below (Acceptable/Unacceptable)',
                    '7. Files will be cleaned up automatically after analysis submission'
                ]
            }
        }
        
    except Exception as e:
        return {'success': False, 'error': f'Unexpected error: {str(e)}'}

def get_latest_automation1_studio():
    """Find the latest version of Automation1 Studio"""
    import glob
    base_path = r"C:\Program Files (x86)\Aerotech\Controller Version Selector\Bin\Automation1"
    
    if not os.path.exists(base_path):
        raise Exception("Automation1 installation not found")
    
    versions = glob.glob(os.path.join(base_path, "*"))
    if not versions:
        raise Exception("No Automation1 versions found")
    
    # Sort versions and get the latest
    latest_version = max(versions, key=lambda x: tuple(map(int, os.path.basename(x).split('.'))))
    studio_exe = os.path.join(latest_version, "release", "Bin", "Automation1Studio.exe")
    
    if not os.path.exists(studio_exe):
        raise Exception(f"Automation1Studio.exe not found at {studio_exe}")
    
    return studio_exe

def is_automation1_studio_running():
    """Check if Automation1 Studio is already running"""
    import psutil
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            if 'Automation1Studio' in proc.info['name']:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return False

def cleanup_uploaded_files(controller, uploaded_files):
    """Clean up uploaded DAT files from controller"""
    try:
        for dat_file in uploaded_files:
            try:
                controller.files.delete(dat_file)
                print(f"Cleaned up: {dat_file}")
            except Exception as e:
                print(f"Failed to cleanup {dat_file}: {str(e)}")
    except Exception as e:
        print(f"Error during cleanup: {str(e)}")

def wait_for_automation1_window(timeout=None):
    """Wait for Automation1 Studio window to appear and return window object"""
    import pygetwindow as gw
    import pyautogui
    import time
    
    if timeout is None:
        timeout = GUI_AUTOMATION_TIMEOUT
    
    # Configure PyAutoGUI safety
    pyautogui.FAILSAFE = PYAUTOGUI_FAILSAFE
    pyautogui.PAUSE = CLICK_DELAY
    
    start_time = time.time()
    print("Waiting for Automation1 Studio window to appear...")
    
    while time.time() - start_time < timeout:
        try:
            # Look for Automation1 Studio window
            windows = gw.getWindowsWithTitle("Automation1 Studio")
            if not windows:
                windows = gw.getWindowsWithTitle("Configure - Aerotech Automation1 Studio")
            
            if windows:
                window = windows[0]
                print(f"Found Studio window: {window.title}")
                
                # Try to activate window, but don't fail if it doesn't work
                try:
                    if window.isMinimized:
                        window.restore()
                    window.activate()
                except Exception as activation_error:
                    # Ignore activation errors - Windows success codes often appear as exceptions
                    print(f"Window activation had minor issue (ignoring): {activation_error}")
                
                # Always return the window once found - activation issues are not critical
                print("Studio window found - returning immediately")
                time.sleep(0.5)  # Brief pause to let window settle
                return window
                
        except Exception as e:
            # Only log actual errors, not normal "window not found yet" cases
            if "Error code from Windows: 0" not in str(e):
                print(f"Error finding window: {e}")
            
        # Show progress every few seconds instead of spamming
        elapsed = time.time() - start_time
        if int(elapsed) % 3 == 0 and elapsed > 0:
            print(f"Still waiting for Studio window... ({int(elapsed)}s elapsed)")
            
        time.sleep(1)
    
    raise Exception("Automation1 Studio window not found within timeout period")

def handle_controller_selection_dialog(studio_window):
    """Handle the initial controller selection dialog that appears when Studio starts"""
    import pyautogui
    import time
    
    print("Handling controller selection dialog...")
    
    try:
        # Ensure window is active
        studio_window.activate()
        time.sleep(1)
        
        # This IS the Studio window - not a dialog over it!
        # The Connect button is part of the main Studio window interface
        print(f"Studio window bounds: {studio_window.left}, {studio_window.top}, {studio_window.width}x{studio_window.height}")
        
        # FORGET THE COORDINATES! ST03 (Local) is already selected.
        # Just use keyboard navigation - much more reliable!
        
        print("ST03 (Local) is already selected - using keyboard to click Connect...")
        
        # Method 1: Tab to the Connect button and press Enter
        print("Trying Tab navigation to Connect button...")
        pyautogui.press('tab')  # Move to Connect button
        time.sleep(0.5)
        pyautogui.press('enter')  # Click Connect
        time.sleep(1)
        
        # Method 2: Try pressing Enter directly (might work if Connect is focused)
        print("Trying Enter key directly...")
        pyautogui.press('enter')
        time.sleep(1)
        
        # Method 3: Try Space key (sometimes works for buttons)
        print("Trying Space key...")
        pyautogui.press('space')
        time.sleep(1)
        
        # Wait for connection and interface change
        print("Waiting for Studio interface to load...")
        time.sleep(3)
        
        print("Controller selection completed successfully")
        
    except Exception as e:
        print(f"Error in controller selection: {e}")
        raise Exception(f"Failed to handle controller selection dialog: {str(e)}")

def navigate_to_controller_files(studio_window):
    """Navigate to Controller Files section in Automation1 Studio"""
    import pyautogui
    import time
    
    print("Navigating to Controller Files...")
    
    try:
        # Ensure window is active
        studio_window.activate()
        time.sleep(0.5)
        
        # Click on Controller Files in the left sidebar at its fixed position
        # Since Studio is fullscreen and Controller Files is always in same position
        
        # Based on typical Studio layout for fullscreen window
        controller_files_x = studio_window.left + 120  # Left sidebar position
        controller_files_y = studio_window.top + 200   # Controller Files menu item
        
        print(f"Clicking Controller Files at ({controller_files_x}, {controller_files_y})")
        pyautogui.click(controller_files_x, controller_files_y)
        time.sleep(1)  # Wait for navigation
        
        print("Successfully navigated to Controller Files")
        
    except Exception as e:
        print(f"Error navigating to Controller Files: {e}")
        raise Exception(f"Failed to navigate to Controller Files: {str(e)}")

def open_dat_file_in_studio(dat_filename, studio_window):
    """Open a specific DAT file in Automation1 Studio by double-clicking it"""
    import pyautogui
    import time
    
    # Ensure window is active
    studio_window.activate()
    time.sleep(0.5)
    
    try:
        print(f"Looking for and opening file: {dat_filename}")
        
        # Based on the screenshot, the file list area is in the main panel
        # Define the file list area coordinates
        window_left = studio_window.left
        window_top = studio_window.top
        
        # File list area coordinates (based on the Controller Files screenshot)
        file_list_left = window_left + 370   # Start of main file panel
        file_list_top = window_top + 190     # Below the toolbar/headers
        file_list_width = 1000               # Width of file list area
        file_list_height = 400               # Height of file list area
        
        print(f"File list area: ({file_list_left}, {file_list_top}) size: {file_list_width}x{file_list_height}")
        
        # Method 1: Click in file list and use keyboard navigation to find the file
        print("Clicking in file list area to focus it...")
        file_list_center_x = file_list_left + file_list_width // 2
        file_list_center_y = file_list_top + 100  # Click in upper part of file list
        
        pyautogui.click(file_list_center_x, file_list_center_y)
        time.sleep(0.5)
        
        # Use Home key to go to top of file list, then arrow keys to navigate
        print("Navigating through file list...")
        pyautogui.press('home')  # Go to top of list
        time.sleep(0.3)
        
        # Navigate down through files looking for our DAT file
        # Since we only uploaded a few files, we can just arrow down a few times
        for i in range(10):  # Max 10 files to check
            pyautogui.press('down')
            time.sleep(0.2)
            
            # After a few down arrows, try double-clicking the current selection
            # This is a simple approach since we know our files should be visible
            if i >= 2:  # Skip first couple entries (might be folders)
                print(f"Trying to open file at position {i+1}")
                pyautogui.press('enter')  # Or double-click current selection
                time.sleep(1)
                
                # Check if dialog appeared (try to handle it)
                try:
                    handle_visualizer_dialog()
                    print(f"Successfully opened a DAT file")
                    return  # Success - file opened
                except:
                    # Dialog didn't appear, continue to next file
                    continue
        
        # If we get here, we didn't find/open the file successfully
        print(f"Could not locate and open {dat_filename}")
        
    except Exception as e:
        print(f"Error opening DAT file {dat_filename}: {e}")
        # Don't raise exception - continue with next file

def handle_visualizer_dialog():
    """Handle the Data Visualizer dialog by selecting the bottom option and clicking OK"""
    import pyautogui
    import time
    
    try:
        print("Handling 'Choose a module to open the file' dialog...")
        
        # Wait for dialog to appear
        time.sleep(1)
        
        # Need to select "Data Visualizer - Visualize" (the bottom option)
        print("Selecting 'Data Visualizer - Visualize' option...")
        
        # Get the current Studio window for relative positioning
        import pygetwindow as gw
        studio_windows = gw.getWindowsWithTitle("Automation1 Studio")
        if studio_windows:
            studio_window = studio_windows[0]
            studio_center_x = studio_window.left + studio_window.width // 2
            studio_center_y = studio_window.top + studio_window.height // 2
        else:
            # Fallback to screen center if window not found
            screen_width = pyautogui.size().width
            screen_height = pyautogui.size().height
            studio_center_x = screen_width // 2
            studio_center_y = screen_height // 2
        
        # Click on the "Data Visualizer - Visualize" option (bottom option in the list)
        visualize_option_x = studio_center_x  # Center of dialog
        visualize_option_y = studio_center_y + 10  # Slightly below center (bottom option)
        
        print(f"Clicking 'Data Visualizer - Visualize' option at ({visualize_option_x}, {visualize_option_y})")
        pyautogui.click(visualize_option_x, visualize_option_y)
        time.sleep(0.5)
        
        # Now click the OK button
        ok_button_x = studio_center_x + 100  # Right side of dialog
        ok_button_y = studio_center_y + 50  # Bottom of dialog
        
        print(f"Clicking OK button at ({ok_button_x}, {ok_button_y})")
        pyautogui.click(ok_button_x, ok_button_y)
        
        # Wait for Data Visualizer to load
        time.sleep(2)
        
        print("Data Visualizer dialog handled successfully - file should now be open")
        
    except Exception as e:
        print(f"Warning: Could not handle visualizer dialog: {e}")
        # Don't raise exception - the file might still open

# Initialize database on startup
init_database()
# Note: JSON log is now independent - no automatic migration

if __name__ == '__main__':
    # Configure SSL context based on configuration
    ssl_context = None
    protocol = "HTTP"
    
    if USE_HTTPS:
        try:
            if SSL_CERT_FILE and SSL_KEY_FILE:
                # Use provided certificate files
                ssl_context = (SSL_CERT_FILE, SSL_KEY_FILE)
                print(f"Using SSL certificate: {SSL_CERT_FILE}")
            else:
                # Use self-signed certificate
                ssl_context = 'adhoc'
                print("Using self-signed SSL certificate")
            protocol = "HTTPS"
        except ImportError:
            print("ERROR: pyopenssl not installed for HTTPS.")
            print("Install with: pip install pyopenssl")
            print("Falling back to HTTP...")
            ssl_context = None
            protocol = "HTTP"
    
    # Start server
    print(f"Starting Flask server with {protocol}...")
    if ssl_context:
        print(f"Server will be available at: https://{HOST}:{PORT}")
        if ssl_context == 'adhoc':
            print("Note: Self-signed certificate - browsers will show security warning")
            print("For production, configure SSL_CERT_FILE and SSL_KEY_FILE in config.py")
    else:
        print(f"Server will be available at: http://{HOST}:{PORT}")
    
    print("Press Ctrl+C to stop the server")
    print("-" * 50)
    
    app.run(debug=DEBUG, host=HOST, port=PORT, ssl_context=ssl_context)
