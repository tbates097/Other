# Template Management

## Overview

This directory contains the **master copies** of all templates used in the application. To prevent duplication and maintenance issues, always use these templates as the single source of truth.

## Usage

Use the `template_utils.py` module to load templates from this central location:

```python
from shared.template_utils import render_template

# Render a template with context
html_content = render_template('dashboard_template.html', 
                               title='My Dashboard',
                               description='Dashboard description', 
                               plots=plots_data)
```

## Important Notes

- **DO NOT** create duplicate copies of templates in other directories
- **DO NOT** modify templates in other locations
- Always make template changes only in this central location
- Run tests after making template changes to ensure compatibility

## Troubleshooting

If you're seeing template code like `{% if 'google_chart_' in plot.url %}` appearing in rendered HTML:

1. Make sure you're using the template loading utilities in `shared.template_utils`
2. Check that template variables are properly defined before rendering
3. Verify that Jinja2 is correctly processing the templates

### Known Issues

Previously, multiple copies of templates existed in the codebase:
- `/shared/templates/dashboard_template.html`
- `/server/templates/dashboard_template.html` 
- `/server/templates/shared/dashboard_template.html`

This led to:
1. Inconsistent updates when one file was modified but others weren't
2. Template syntax appearing as raw text when variable checks failed in one version but not others
3. Maintenance overhead when changes needed to be applied to multiple files

The solution was to:
1. Centralize templates in the `/shared/templates/` directory
2. Create utility functions to load templates from this central location
3. Update code to use these utilities instead of loading files directly
4. Add safeguards like `{% if plot.url and 'google_chart_' in plot.url %}` to prevent errors

## Migration

If you find duplicate templates elsewhere, remove them and update the code to use the central template utilities. 