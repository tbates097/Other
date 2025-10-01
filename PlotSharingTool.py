import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import http.server
import socketserver
import threading
import webbrowser
import socket
import shutil
import json
from datetime import datetime
import re

# Function to get output directory
def get_output_directory(subfolder=""):
    """
    Get the output directory path in the user's profile folder and create it if it doesn't exist.
    
    Args:
        subfolder (str): Optional subfolder to create within the main output directory
        
    Returns:
        str: Path to the output directory
    """
    # Get user profile directory
    user_profile = os.environ.get('USERPROFILE')
    
    # Create main output directory
    output_dir = os.path.join(user_profile, "MetrologyDatabaseTool")
    os.makedirs(output_dir, exist_ok=True)
    
    # If subfolder is specified, create it within the main directory
    if subfolder:
        output_dir = os.path.join(output_dir, subfolder)
        os.makedirs(output_dir, exist_ok=True)
    
    return output_dir

# Constants
AEROTECH_BLUE = "#004C97"
AEROTECH_LIGHT_BLUE = "#0077C8"
AEROTECH_GRAY = "#54585A"
PORT = 8000
PLOTS_DIR = os.path.join(get_output_directory(), "Plots")
WEB_DIR = os.path.join(get_output_directory(), "WebShare")
CONFIG_FILE = os.path.join(get_output_directory(), "plot_sharing_config.json")

class PlotSharingTool:
    def __init__(self, root):
        self.root = root
        self.root.title("Metrology Plot Sharing Tool")
        self.root.geometry("1200x1000")  # Increased height further
        self.root.minsize(1000, 900)  # Increased minimum height
        self.server_thread = None
        self.server = None
        self.server_running = False
        self.selected_plots = []
        self.external_plots = []  # List to store external plot URLs
        self.plot_descriptions = {}  # Dictionary to store plot descriptions
        self.page_title = tk.StringVar(value="Metrology Analysis Dashboard")
        self.page_description = tk.StringVar(value="This dashboard shows key metrics from the metrology database.")
        self.plots_directory = tk.StringVar(value=PLOTS_DIR)
        
        # Load configuration if exists
        self.load_config()
        
        # Configure styles
        self.configure_styles()
        
        # Create main frame
        self.main_frame = ttk.Frame(self.root, padding="10")
        self.main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Create UI elements
        self.create_ui()
        
        # Center window
        self.center_window()
        
        # Scan for available plots
        self.scan_plots()
    
    def configure_styles(self):
        """Configure ttk styles for the application"""
        style = ttk.Style()
        style.configure("TFrame", background="#f0f0f0")
        style.configure("TLabel", background="#f0f0f0", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10))
        style.configure("Header.TLabel", font=("Segoe UI", 14, "bold"), foreground=AEROTECH_BLUE)
        style.configure("Subheader.TLabel", font=("Segoe UI", 12, "bold"), foreground=AEROTECH_GRAY)
        style.configure("TCheckbutton", background="#f0f0f0")
        style.configure("Blue.TButton", background=AEROTECH_BLUE, foreground="white")
        
    def center_window(self):
        """Center the window on the screen"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')
    
    def create_ui(self):
        """Create the user interface"""
        # Title section
        title_frame = ttk.Frame(self.main_frame)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(title_frame, text="Metrology Plot Sharing Tool", style="Header.TLabel").pack(anchor=tk.W)
        ttk.Separator(title_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=5)
        
        # Create top section for settings
        top_section = ttk.Frame(self.main_frame)
        top_section.pack(fill=tk.X, pady=5)
        
        # Page settings section - make it take less vertical space
        settings_frame = ttk.LabelFrame(top_section, text="Page Settings", padding=10)
        settings_frame.pack(fill=tk.X, pady=5)
        
        # Two-column layout for settings
        settings_left = ttk.Frame(settings_frame)
        settings_left.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        
        settings_right = ttk.Frame(settings_frame)
        settings_right.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # Left column - Title and Description
        ttk.Label(settings_left, text="Page Title:").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Entry(settings_left, textvariable=self.page_title, width=40).grid(row=0, column=1, sticky=tk.W, pady=5)
        
        ttk.Label(settings_left, text="Description:").grid(row=1, column=0, sticky=tk.NW, pady=5)
        
        # Description text area
        desc_container = ttk.Frame(settings_left)
        desc_container.grid(row=1, column=1, sticky=tk.W, pady=5)
        
        self.description_text = tk.Text(desc_container, width=40, height=4, wrap=tk.WORD, 
                                       font=("Segoe UI", 10))
        self.description_text.pack(side=tk.LEFT, fill=tk.BOTH)
        self.description_text.insert("1.0", self.page_description.get())
        
        # Add scrollbar for description
        desc_scrollbar = ttk.Scrollbar(desc_container, command=self.description_text.yview)
        desc_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.description_text.config(yscrollcommand=desc_scrollbar.set)
        
        # Add a hint about formatting
        ttk.Label(settings_left, text="Tip: You can use basic formatting in the description", 
                 font=("Segoe UI", 8), foreground=AEROTECH_GRAY).grid(row=2, column=1, sticky=tk.W)
        
        # Right column - Plots directory
        ttk.Label(settings_right, text="Plots Directory:").grid(row=0, column=0, sticky=tk.W, pady=5)
        dir_frame = ttk.Frame(settings_right)
        dir_frame.grid(row=0, column=1, sticky=tk.W, pady=5)
        
        ttk.Entry(dir_frame, textvariable=self.plots_directory, width=40).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(dir_frame, text="Browse...", command=self.browse_plots_dir).pack(side=tk.LEFT, padx=(0, 5))
        
        # Create notebook for tabs - make it take more space but not too much
        notebook = ttk.Notebook(self.main_frame)
        notebook.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Tab for local plots
        local_plots_tab = ttk.Frame(notebook)
        notebook.add(local_plots_tab, text="Local Plots")
        
        # Tab for external plots
        external_plots_tab = ttk.Frame(notebook)
        notebook.add(external_plots_tab, text="Google/External Plots")
        
        # ===== LOCAL PLOTS TAB =====
        # Available plots section
        plots_frame = ttk.LabelFrame(local_plots_tab, text="Available Plots", padding=5)
        plots_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Create a frame for the plot list with scrollbar
        plot_list_frame = ttk.Frame(plots_frame)
        plot_list_frame.pack(fill=tk.BOTH, expand=True)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(plot_list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Plot listbox with checkboxes - reduced height
        self.plot_list = tk.Listbox(plot_list_frame, selectmode=tk.MULTIPLE, 
                                    yscrollcommand=scrollbar.set, height=10)
        self.plot_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.plot_list.yview)
        
        # Bind selection event
        self.plot_list.bind('<<ListboxSelect>>', self.on_plot_select)
        
        # Plot description section - more compact
        desc_frame = ttk.LabelFrame(plots_frame, text="Plot Description", padding=5)
        desc_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.plot_description_var = tk.StringVar()
        self.description_entry = ttk.Entry(desc_frame, textvariable=self.plot_description_var, width=50, state=tk.DISABLED)
        self.description_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        self.save_desc_btn = ttk.Button(desc_frame, text="Save Description", command=self.save_plot_description, state=tk.DISABLED)
        self.save_desc_btn.pack(side=tk.RIGHT)
        
        # Refresh button for local plots
        refresh_btn = ttk.Button(plots_frame, text="Refresh Plot List", command=self.scan_plots)
        refresh_btn.pack(anchor=tk.W, pady=(5, 0))
        
        # ===== EXTERNAL PLOTS TAB =====
        # External plots section
        external_frame = ttk.LabelFrame(external_plots_tab, text="Google/External Plots", padding=5)
        external_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Create a frame for the external plot list
        external_list_frame = ttk.Frame(external_frame)
        external_list_frame.pack(fill=tk.BOTH, expand=True)
        
        # Scrollbar for external plots
        ext_scrollbar = ttk.Scrollbar(external_list_frame)
        ext_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # External plots listbox - reduced height
        self.external_list = tk.Listbox(external_list_frame, yscrollcommand=ext_scrollbar.set, height=8)
        self.external_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ext_scrollbar.config(command=self.external_list.yview)
        
        # Add external plot section
        add_frame = ttk.Frame(external_frame)
        add_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.external_title_var = tk.StringVar()
        self.external_url_var = tk.StringVar()
        self.external_description_var = tk.StringVar()
        
        ttk.Label(add_frame, text="Plot Title:").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Entry(add_frame, textvariable=self.external_title_var, width=30).grid(row=0, column=1, sticky=tk.W, pady=5)
        
        ttk.Label(add_frame, text="Plot URL:").grid(row=1, column=0, sticky=tk.W, pady=5)
        ttk.Entry(add_frame, textvariable=self.external_url_var, width=50).grid(row=1, column=1, sticky=tk.W, pady=5)
        
        ttk.Label(add_frame, text="Description:").grid(row=2, column=0, sticky=tk.W, pady=5)
        ttk.Entry(add_frame, textvariable=self.external_description_var, width=50).grid(row=2, column=1, sticky=tk.W, pady=5)
        
        # Buttons for external plots
        ext_btn_frame = ttk.Frame(external_frame)
        ext_btn_frame.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Button(ext_btn_frame, text="Add External Plot", command=self.add_external_plot).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(ext_btn_frame, text="Remove Selected", command=self.remove_external_plot).pack(side=tk.LEFT)
        
        # Add a hint about Google charts
        ttk.Label(external_frame, text="Tip: For Google charts, use the 'Publish chart' option in Google Sheets and select 'Interactive' chart", 
                 font=("Segoe UI", 8), foreground=AEROTECH_GRAY).pack(anchor=tk.W, pady=(5, 0))
        
        # Add help button for Google charts
        help_btn = ttk.Button(external_frame, text="Help with Google Charts", command=self.show_google_chart_help)
        help_btn.pack(anchor=tk.W, pady=(5, 0))
        
        # Buttons frame (main) - Improved layout with more space
        buttons_frame = ttk.LabelFrame(self.main_frame, text="Actions", padding=5)
        buttons_frame.pack(fill=tk.X, pady=5)
        
        # Left side buttons
        left_buttons = ttk.Frame(buttons_frame)
        left_buttons.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # Preview button
        preview_btn = ttk.Button(left_buttons, text="Preview Page", command=self.preview_page, width=15)
        preview_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        # Start/Stop server button
        self.server_btn = ttk.Button(left_buttons, text="Start Server", command=self.toggle_server, width=15)
        self.server_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        # Right side buttons
        right_buttons = ttk.Frame(buttons_frame)
        right_buttons.pack(side=tk.RIGHT, fill=tk.X)
        
        # Reset button
        reset_btn = ttk.Button(right_buttons, text="Reset All", command=self.reset_all, width=15)
        reset_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        # Generate page button
        generate_btn = ttk.Button(right_buttons, text="Generate Page", command=self.generate_page, width=15)
        generate_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        # Server status frame
        status_frame = ttk.LabelFrame(self.main_frame, text="Server Status", padding=5)
        status_frame.pack(fill=tk.X, pady=5)
        
        self.status_label = ttk.Label(status_frame, text="Server is not running")
        self.status_label.pack(anchor=tk.W)
        
        self.url_label = ttk.Label(status_frame, text="")
        self.url_label.pack(anchor=tk.W)
    
    def load_config(self):
        """Load configuration from file if it exists"""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    config = json.load(f)
                    self.page_title.set(config.get('page_title', "Metrology Analysis Dashboard"))
                    self.page_description.set(config.get('page_description', "This dashboard shows key metrics from the metrology database."))
                    self.plots_directory.set(config.get('plots_directory', PLOTS_DIR))
                    self.selected_plots = config.get('selected_plots', [])
                    self.external_plots = config.get('external_plots', [])
                    self.plot_descriptions = config.get('plot_descriptions', {})
                    
                    # Populate external plots list
                    for plot in self.external_plots:
                        self.external_list.insert(tk.END, f"{plot['title']} ({plot['url']})")
            except Exception as e:
                print(f"Error loading config: {e}")
    
    def save_config(self):
        """Save current configuration to file"""
        config = {
            'page_title': self.page_title.get(),
            'page_description': self.page_description.get(),
            'plots_directory': self.plots_directory.get(),
            'selected_plots': self.selected_plots,
            'external_plots': self.external_plots,
            'plot_descriptions': self.plot_descriptions
        }
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(config, f, indent=4)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def browse_plots_dir(self):
        """Open a dialog to select the plots directory"""
        directory = filedialog.askdirectory(
            initialdir=self.plots_directory.get(),
            title="Select Plots Directory"
        )
        if directory:  # If a directory was selected (not cancelled)
            self.plots_directory.set(directory)
            self.scan_plots()  # Refresh the plot list with the new directory
    
    def scan_plots(self):
        """Scan the Plots directory for available plots"""
        self.plot_list.delete(0, tk.END)
        self.available_plots = []
        
        plots_dir = self.plots_directory.get()
        if not os.path.exists(plots_dir):
            messagebox.showwarning("Warning", f"Plots directory '{plots_dir}' not found. Please select a valid directory.")
            return
        
        # Get all HTML files in the Plots directory
        for file in os.listdir(plots_dir):
            if file.endswith(".html"):
                self.available_plots.append(file)
                self.plot_list.insert(tk.END, file)
        
        # Select previously selected plots
        for i, plot in enumerate(self.available_plots):
            if plot in self.selected_plots:
                self.plot_list.selection_set(i)
    
    def on_plot_select(self, event):
        """Handle plot selection"""
        # Get currently selected plots
        selected_indices = self.plot_list.curselection()
        self.selected_plots = [self.available_plots[i] for i in selected_indices]
        
        # Update the description editor if a single plot is selected
        if len(selected_indices) == 1:
            selected_plot = self.available_plots[selected_indices[0]]
            self.plot_description_var.set(self.plot_descriptions.get(selected_plot, ""))
            self.description_entry.config(state=tk.NORMAL)
            self.save_desc_btn.config(state=tk.NORMAL)
        else:
            self.plot_description_var.set("")
            self.description_entry.config(state=tk.DISABLED)
            self.save_desc_btn.config(state=tk.DISABLED)
    
    def generate_page(self):
        """Generate the HTML page with selected plots"""
        # Update page_description from Text widget before generating
        self.page_description.set(self.description_text.get("1.0", "end-1c"))
        
        if not self.selected_plots:
            messagebox.showwarning("Warning", "No plots selected. Please select at least one plot.")
            return
        
        # Create web directory if it doesn't exist
        os.makedirs(WEB_DIR, exist_ok=True)
        
        # Copy selected plots to web directory
        plots_dir = self.plots_directory.get()
        for plot in self.selected_plots:
            src = os.path.join(plots_dir, plot)
            dst = os.path.join(WEB_DIR, plot)
            shutil.copy2(src, dst)
        
        # Generate HTML page
        html_content = self.generate_html()
        
        # Write HTML to file
        index_path = os.path.join(WEB_DIR, "index.html")
        with open(index_path, 'w') as f:
            f.write(html_content)
        
        # Save configuration
        self.save_config()
        
        messagebox.showinfo("Success", f"Dashboard page generated successfully at {index_path}")
        
        # If server is running, open the page
        if self.server_running:
            self.open_dashboard()
    
    def generate_html(self):
        """Generate HTML content for the dashboard"""
        title = self.page_title.get()
        description = self.page_description.get()
        
        # Start HTML content
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 0;
            background-color: #f5f5f5;
        }}
        .header {{
            background-color: {AEROTECH_BLUE};
            color: white;
            padding: 20px;
            text-align: center;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }}
        .description {{
            margin-bottom: 30px;
            padding: 25px;
            background-color: white;
            border-radius: 8px;
            box-shadow: 0 3px 10px rgba(0,0,0,0.1);
            line-height: 1.7;
            font-size: 16px;
            border-left: 5px solid {AEROTECH_BLUE};
            position: relative;
        }}
        .description p {{
            margin: 0 0 15px 0;
        }}
        .description p:last-child {{
            margin-bottom: 0;
        }}
        .description small {{
            color: #666;
            font-style: italic;
            display: block;
            text-align: right;
            margin-top: 15px;
            border-top: 1px solid #eee;
            padding-top: 10px;
        }}
        .description::before {{
            content: '"';
            font-size: 60px;
            color: {AEROTECH_BLUE};
            opacity: 0.1;
            position: absolute;
            top: 10px;
            left: 15px;
            font-family: Georgia, serif;
            line-height: 1;
        }}
        .plot-container {{
            display: flex;
            flex-wrap: wrap;
            gap: 20px;
            justify-content: center;
        }}
        .plot-item {{
            background-color: white;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
            padding: 15px;
            margin-bottom: 20px;
            width: 100%;
        }}
        .plot-title {{
            font-size: 18px;
            font-weight: bold;
            margin-bottom: 10px;
            color: {AEROTECH_BLUE};
            border-bottom: 1px solid #eee;
            padding-bottom: 8px;
        }}
        .plot-description {{
            margin-bottom: 15px;
            font-size: 14px;
            color: #555;
            line-height: 1.4;
        }}
        .plot-frame {{
            width: 100%;
            height: 600px;
            border: none;
        }}
        /* Special styling for Google charts - simplified */
        .google-chart {{
            width: 100%;
            height: 600px;
            border: none;
        }}
        .footer {{
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 12px;
            border-top: 1px solid #ddd;
            margin-top: 30px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>{title}</h1>
    </div>
    <div class="container">
        <div class="description">
            <p>{description}</p>
            <small>Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}</small>
        </div>
        <div class="plot-container">
"""
        
        # Add local plots
        for plot in self.selected_plots:
            plot_title = self.clean_plot_title(plot)
            plot_description = self.plot_descriptions.get(plot, f"Local plot from {plot}")
            html += f"""
            <div class="plot-item">
                <div class="plot-title">{plot_title}</div>
                <div class="plot-description">{plot_description}</div>
                <iframe class="plot-frame" src="{plot}"></iframe>
            </div>
"""
        
        # Add external plots
        for plot in self.external_plots:
            description = plot.get('description', 'External plot')
            # Check if it's a Google chart
            is_google_chart = 'docs.google.com' in plot['url']
            frame_class = "google-chart" if is_google_chart else "plot-frame"
            
            if is_google_chart:
                # Use the original URL without modifications
                chart_url = plot['url']
                
                html += f"""
            <div class="plot-item">
                <div class="plot-title">{plot['title']}</div>
                <div class="plot-description">{description}</div>
                <iframe class="plot-frame" src="{chart_url}" frameborder="0" width="100%" height="600px" style="border:none;"></iframe>
            </div>
"""
            else:
                html += f"""
            <div class="plot-item">
                <div class="plot-title">{plot['title']}</div>
                <div class="plot-description">{description}</div>
                <iframe class="{frame_class}" src="{plot['url']}"></iframe>
            </div>
"""
        
        # Close HTML
        html += """
        </div>
    </div>
    <div class="footer">
        <p>Created with Metrology Plot Sharing Tool</p>
    </div>
</body>
</html>
"""
        return html
    
    def clean_plot_title(self, filename):
        """Convert filename to a readable title"""
        # Remove file extension
        title = os.path.splitext(filename)[0]
        
        # Replace underscores and hyphens with spaces
        title = title.replace('_', ' ').replace('-', ' ')
        
        # Remove date/time stamps (common in auto-generated filenames)
        title = re.sub(r'\d{8}_\d{6}', '', title)
        
        # Clean up extra spaces
        title = re.sub(r'\s+', ' ', title).strip()
        
        return title
    
    def toggle_server(self):
        """Start or stop the web server"""
        if self.server_running:
            self.stop_server()
        else:
            self.start_server()
    
    def start_server(self):
        """Start the web server"""
        if not os.path.exists(WEB_DIR):
            os.makedirs(WEB_DIR, exist_ok=True)
            # Create a placeholder index.html if it doesn't exist
            if not os.path.exists(os.path.join(WEB_DIR, "index.html")):
                with open(os.path.join(WEB_DIR, "index.html"), 'w') as f:
                    f.write("<html><body><h1>Metrology Dashboard</h1><p>No content has been generated yet.</p></body></html>")
        
        # Get local IP address
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        
        # Create and start the server
        handler = http.server.SimpleHTTPRequestHandler
        self.server = socketserver.TCPServer(("", PORT), handler)
        
        # Change to the web directory
        os.chdir(WEB_DIR)
        
        # Start server in a separate thread
        self.server_thread = threading.Thread(target=self.server.serve_forever)
        self.server_thread.daemon = True
        self.server_thread.start()
        
        self.server_running = True
        self.server_btn.config(text="Stop Server")
        self.status_label.config(text=f"Server is running on port {PORT}")
        self.url_label.config(text=f"URL: http://{local_ip}:{PORT}")
        
        messagebox.showinfo("Server Started", f"Web server started at http://{local_ip}:{PORT}")
    
    def stop_server(self):
        """Stop the web server"""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            self.server_thread = None
            self.server_running = False
            self.server_btn.config(text="Start Server")
            self.status_label.config(text="Server is not running")
            self.url_label.config(text="")
            
            # Change back to the original directory
            os.chdir(os.path.dirname(os.path.abspath(__file__)))
            
            messagebox.showinfo("Server Stopped", "Web server has been stopped")
    
    def preview_page(self):
        """Generate and preview the page"""
        self.generate_page()
        self.open_dashboard()
    
    def open_dashboard(self):
        """Open the dashboard in the default web browser"""
        if self.server_running:
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            webbrowser.open(f"http://{local_ip}:{PORT}")
        else:
            index_path = os.path.join(WEB_DIR, "index.html")
            if os.path.exists(index_path):
                webbrowser.open(f"file://{os.path.abspath(index_path)}")
            else:
                messagebox.showwarning("Warning", "Dashboard page not found. Generate it first.")
    
    def add_external_plot(self):
        """Add an external plot URL to the list"""
        title = self.external_title_var.get().strip()
        url = self.external_url_var.get().strip()
        description = self.external_description_var.get().strip()
        
        if not title or not url:
            messagebox.showwarning("Warning", "Please enter both a title and URL for the external plot.")
            return
        
        if not url.startswith(('http://', 'https://')):
            messagebox.showwarning("Warning", "URL must start with http:// or https://")
            return
        
        # Add to the list
        self.external_plots.append({
            'title': title, 
            'url': url,
            'description': description
        })
        self.external_list.insert(tk.END, f"{title} ({url})")
        
        # Clear the entry fields
        self.external_title_var.set("")
        self.external_url_var.set("")
        self.external_description_var.set("")
    
    def remove_external_plot(self):
        """Remove the selected external plot"""
        selected = self.external_list.curselection()
        if not selected:
            return
        
        # Remove from the list
        index = selected[0]
        self.external_plots.pop(index)
        self.external_list.delete(index)

    def save_plot_description(self):
        """Save the description for the selected plot"""
        selected = self.plot_list.curselection()
        if not selected:
            return
        
        selected_plot = self.available_plots[selected[0]]
        description = self.plot_description_var.get()
        
        # Save the description
        self.plot_descriptions[selected_plot] = description
        messagebox.showinfo("Success", f"Description saved for {selected_plot}")

    def reset_all(self):
        """Reset all selections and settings to start over"""
        if messagebox.askyesno("Reset Confirmation", "This will clear all your selections and settings. Continue?"):
            # Reset page settings
            self.page_title.set("Metrology Analysis Dashboard")
            self.page_description.set("This dashboard shows key metrics from the metrology database.")
            
            # Update the description text widget
            self.description_text.delete("1.0", tk.END)
            self.description_text.insert("1.0", self.page_description.get())
            
            # Reset plot selections
            self.selected_plots = []
            self.plot_list.selection_clear(0, tk.END)
            
            # Reset external plots
            self.external_plots = []
            self.external_list.delete(0, tk.END)
            
            # Reset plot descriptions
            self.plot_descriptions = {}
            self.plot_description_var.set("")
            self.description_entry.config(state=tk.DISABLED)
            self.save_desc_btn.config(state=tk.DISABLED)
            
            # Reset entry fields
            self.external_title_var.set("")
            self.external_url_var.set("")
            self.external_description_var.set("")
            
            # Notify user
            messagebox.showinfo("Reset Complete", "All selections and settings have been reset.")
            
            # Save the empty configuration
            self.save_config()

    def show_google_chart_help(self):
        """Show help information for Google charts"""
        help_text = """How to Properly Embed Google Charts:

1. Open your Google Sheet with the chart
2. Click on the chart to select it
3. Click the three-dot menu in the top-right corner of the chart
4. Select "Publish chart"
5. In the dialog that appears:
   - Choose "Interactive" as the chart type
   - Click "Publish"
6. Copy the provided link (not the embed code)
7. Paste this link in the "Plot URL" field

Tips for best results:
- Make sure your chart has a clear title in Google Sheets
- Set appropriate dimensions in Google Sheets before publishing
- If the chart appears too small, try republishing with different settings
- For best results, use the "Interactive" option rather than "Image"

Note: The chart will maintain the proportions set in Google Sheets.
"""
        
        # Create a help window
        help_window = tk.Toplevel(self.root)
        help_window.title("Google Chart Help")
        help_window.geometry("600x500")
        help_window.minsize(500, 400)
        
        # Add a scrollable text area
        text_frame = ttk.Frame(help_window, padding=10)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Text widget
        text = tk.Text(text_frame, wrap=tk.WORD, yscrollcommand=scrollbar.set)
        text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=text.yview)
        
        # Insert help text
        text.insert(tk.END, help_text)
        text.config(state=tk.DISABLED)  # Make it read-only
        
        # Close button
        close_btn = ttk.Button(help_window, text="Close", command=help_window.destroy)
        close_btn.pack(pady=10)

def main():
    root = tk.Tk()
    app = PlotSharingTool(root)
    root.protocol("WM_DELETE_WINDOW", lambda: on_closing(app))
    root.mainloop()

def on_closing(app):
    """Handle window closing"""
    if app.server_running:
        if messagebox.askyesno("Quit", "The server is still running. Do you want to stop it and quit?"):
            app.stop_server()
            app.root.destroy()
    else:
        app.root.destroy()

if __name__ == "__main__":
    main() 