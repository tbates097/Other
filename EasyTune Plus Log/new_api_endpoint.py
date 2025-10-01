# New API endpoint to add to app.py
# Insert this before the existing @app.route('/api/open_in_automation1', methods=['POST'])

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
