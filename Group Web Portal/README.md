# Group Web Portal

A comprehensive web portal for managing departments, users, dashboards, goals, and training matrices within an organization. Designed for both regular users and administrators, the portal provides robust tools for data visualization, employee management, and departmental oversight.

---

## 🚀 Features

- **User Authentication & Roles**
  - Secure login system with admin and regular user roles
  - Admins have full access to all departments and management features

- **Admin Dashboard**
  - Manage Users: Create, edit, and remove user accounts
  - Manage Departments: Add, edit, and organize departments
  - Manage Dashboards: Create and assign dashboards to departments or users
  - Manage Goals: Set and track employee or departmental goals
  - Manage Training: View and manage department training matrices

- **Dashboards & Data Visualization**
  - Department and user dashboards with dynamic charts (Plotly, etc.)
  - Automated chart generation and scheduling

- **Goals System**
  - Set, track, and manage goals for individuals or departments

- **Training Matrices**
  - Department-wide and individual training matrix management
  - Admin interface for reviewing and updating training records

---

## 🗂️ Project Structure

```
group-web-portal/
│
├── chart_generation/         # Chart and data pipeline logic
│   ├── api/                  # API endpoints for chart generation
│   ├── coordinators/         # Chart/data coordination logic
│   ├── core/                 # Dashboard/data management core
│   ├── generators/           # Chart and department data generators
│   ├── processors/           # Data processing utilities
│   └── utils/                # Utility functions (dates, employees, etc.)
│
├── data/                     # Data sources, configs, and queries
│   ├── bigquery_client.py    # BigQuery integration
│   ├── department_config.py  # Department configuration
│   └── group_reports/        # Departmental data in JSON
│
├── docs/                     # Documentation (guides, etc.)
│
├── goals_dev/                # Goals system (Flask app, templates, DB)
│
├── logs/                     # Log files for services
│
├── scripts/                  # Utility scripts (chart generation, scheduling)
│
├── server/                   # Main Flask web server
│   ├── app.py                # Main Flask application
│   ├── content/              # Static HTML/JSON content per department
│   ├── migrations/           # Database migrations (Alembic)
│   ├── static/               # Static files (charts, CSS, JS, images, uploads)
│   ├── templates/            # Jinja2 HTML templates
│   │   ├── admin/            # Admin interface templates
│   │   ├── shared/           # Shared templates
│   │   └── backup/           # Backup/legacy templates
│   └── uploads/              # Uploaded files and data
│
├── shared/                   # Shared code (chart config, template rendering)
│
├── ssl/                      # SSL certificates (if used)
│
├── visualizations/           # Custom chart/plot scripts
│
└── training_data_result.txt  # Training data output (example)
```

---

## ⚙️ Getting Started

### 1. **Install Requirements**
```bash
pip install -r requirements.txt
```

### 2. **Set Up the Database**
- Run migrations in `server/migrations/` if needed
- Example:  
  ```bash
  flask db upgrade
  ```

### 3. **Run the Server**
```bash
cd server
python app.py
```
- The app will be available at `http://localhost:8082` (or your configured port)

---

## 👤 Admin Features

- Admins can access all management pages via the home dashboard or the Admin dropdown in the navigation bar.
- Admin-only pages include:  
  - Manage Users  
  - Manage Departments  
  - Manage Dashboards  
  - Manage Goals  
  - Manage Training

---

## 📝 Notes

- **Templates:** Unused or legacy templates are in `server/templates/backup/` and can be safely removed if not needed.
- **Data:** Departmental and training data is stored in `data/` and `server/static/charts/`.
- **Extensibility:** The project is modular—new departments, dashboards, or data sources can be added with minimal changes.

---


## 🤝 Contributing

Pull requests and suggestions are welcome! Please open an issue or submit a PR.

---

## 📧 Contact

For questions or support, contact the project maintainer. 