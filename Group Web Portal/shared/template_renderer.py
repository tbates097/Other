import os
import re
from datetime import datetime
from string import Template

# Fallback template in case the file can't be found
FALLBACK_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <title>{{ title }}</title>
    <!-- jQuery library for iframe scaling -->
    <script src="https://ajax.googleapis.com/ajax/libs/jquery/1.12.0/jquery.min.js"></script>
    <script>
    // Script for responsive iframe scaling (courtesy of yazzz from StackOverflow)
    $(function() {
        $(".google-chart-wrapper").each(function() {
            var $wrap = $(this);
            function iframeScaler(){
                var wrapWidth = $wrap.width(); // width of the wrapper
                var wrapHeight = $wrap.height();
                var childWidth = $wrap.children("iframe").width(); // width of child iframe
                var childHeight = $wrap.children("iframe").height(); // child height
                var wScale = wrapWidth / childWidth;
                var hScale = wrapHeight / childHeight;
                var scale = Math.min(wScale, hScale);  // get the lowest ratio
                $wrap.children("iframe").css({"transform": "scale("+scale+")", "transform-origin": "left top" });  // set scale
            };
            $(window).on("resize", iframeScaler);
            $(document).ready(iframeScaler);
        });
    });
    </script>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 0;
            background-color: #f5f5f5;
        }
        .header {
            background-color: #004C97;
            color: white;
            padding: 20px;
            text-align: center;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        .description {
            margin-bottom: 30px;
            padding: 25px;
            background-color: white;
            border-radius: 8px;
            box-shadow: 0 3px 10px rgba(0,0,0,0.1);
            line-height: 1.7;
            font-size: 16px;
            border-left: 5px solid #004C97;
            position: relative;
        }
        .plot-container {
            display: flex;
            flex-wrap: wrap;
            gap: 20px;
            justify-content: center;
        }
        .plot-item {
            background-color: white;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
            padding: 15px;
            margin-bottom: 20px;
            width: 100%;
        }
        .plot-title {
            font-size: 18px;
            font-weight: bold;
            margin-bottom: 10px;
            color: #004C97;
            border-bottom: 1px solid #eee;
            padding-bottom: 8px;
        }
        .plot-description {
            margin-bottom: 15px;
            font-size: 14px;
            color: #555;
            line-height: 1.4;
        }
        .plot-frame {
            width: 100%;
            min-height: 1000px;
            border: none;
        }
        /* Chart container for normal responsive design */
        .chart-container {
            width: 100%;
            display: block;
            margin-bottom: 20px;
            position: relative;
            height: 0;
            padding-bottom: 56.25%; /* 16:9 Aspect Ratio */
            overflow: hidden;
        }
        .chart-container iframe {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            border: none;
        }
        /* New wrapper for the JavaScript scaling method */
        .google-chart-wrapper {
            width: 100%;
            height: 500px;
            overflow: hidden;
            position: relative;
        }
        .google-chart-wrapper iframe {
            position: absolute;
            top: 0;
            left: 0;
            width: 500px;
            height: 294px; /* Default size that will be scaled */
            border: none;
        }
        .footer {
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 12px;
            border-top: 1px solid #ddd;
            margin-top: 30px;
        }
        .google-chart-frame {
            width: 100%;
            height: 100%;
            border: none;
            margin: 0;
            padding: 0;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>{{ title }}</h1>
    </div>
    <div class="container">
        <div class="description">
            <p>{{ description }}</p>
            <small>Last updated: {{ updated_at }}</small>
        </div>

        {% if plots %}
        <div class="plot-container">
            {% for plot in plots %}
            <div class="plot-item">
                <div class="plot-title">{{ plot.title }}</div>
                <div class="plot-description">{{ plot.description }}</div>
                <iframe class="plot-frame" src="{{ plot.src }}"></iframe>
            </div>
            {% endfor %}
        </div>
        {% endif %}

        {% if external_plots %}
        <div class="plot-container">
            {% for plot in external_plots %}
            <div class="plot-item">
                <div class="plot-title">{{ plot.title }}</div>
                <div class="plot-description">{{ plot.description }}</div>
                <div class="google-chart-wrapper">
                    <iframe class="google-chart-frame" src="{{ plot.url }}" scrolling="no" frameborder="0" allowfullscreen="true" style="border: 0; width:100%; height: 500px; overflow: auto;"></iframe>
                </div>
            </div>
            {% endfor %}
        </div>
        {% endif %}
    </div>
    <div class="footer">
        <p>Department Dashboard Portal</p>
    </div>
</body>
</html>"""

class TemplateRenderer:
    """
    A simple template renderer that can be used by both the client and server
    to generate consistent dashboard HTML.
    """
    
    def __init__(self, template_dir=None):
        if template_dir is None:
            # Use absolute path to the templates directory
            self.template_dirs = [
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'shared', 'templates'),
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server', 'templates', 'shared'),
                'shared/templates',
                'server/templates/shared',
                'server/templates'
            ]
        else:
            self.template_dirs = [template_dir]
        
    def _read_template(self, template_name):
        """Read a template file from the template directory"""
        for template_dir in self.template_dirs:
            template_path = os.path.join(template_dir, template_name)
            print(f"Looking for template at: {template_path}")
            try:
                with open(template_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except FileNotFoundError:
                continue
            except Exception as e:
                print(f"Error reading template {template_path}: {str(e)}")
                continue
        
        # If we get here, the template wasn't found in any of the directories
        print(f"Template {template_name} not found in any of the template directories: {self.template_dirs}")
        print("Using fallback template")
        return FALLBACK_TEMPLATE
    
    def _process_jinja_syntax(self, template_content, context):
        """
        Process Jinja-like syntax in the template.
        This is a simplified version that handles basic variable substitution and conditionals.
        """
        # Replace {{ variable }} with actual values
        for key, value in context.items():
            pattern = r'{{\s*' + re.escape(key) + r'\s*}}'
            template_content = re.sub(pattern, str(value), template_content)
        
        # Process {% if condition %} ... {% endif %} blocks
        for key, value in context.items():
            # Handle if blocks
            if_pattern = r'{%\s*if\s+' + re.escape(key) + r'\s*%}(.*?){%\s*endif\s*%}'
            
            def replace_if(match):
                if value:
                    return match.group(1)
                return ''
            
            template_content = re.sub(if_pattern, replace_if, template_content, flags=re.DOTALL)
        
        # Process {% for item in items %} ... {% endfor %} blocks
        for key, value in context.items():
            if isinstance(value, list):
                for_pattern = r'{%\s*for\s+(\w+)\s+in\s+' + re.escape(key) + r'\s*%}(.*?){%\s*endfor\s*%}'
                
                def replace_for(match):
                    item_var = match.group(1)
                    block_content = match.group(2)
                    result = []
                    
                    for item in value:
                        item_content = block_content
                        # Replace {{ item.attribute }} with actual values
                        for item_key, item_value in item.items():
                            item_pattern = r'{{\s*' + re.escape(item_var) + r'\.' + re.escape(item_key) + r'\s*}}'
                            item_content = re.sub(item_pattern, str(item_value), item_content)
                        result.append(item_content)
                    
                    return ''.join(result)
                
                template_content = re.sub(for_pattern, replace_for, template_content, flags=re.DOTALL)
        
        return template_content
    
    def render_dashboard(self, context):
        """
        Render a dashboard with the given context.
        
        Args:
            context (dict): The context to render the dashboard with
            
        Returns:
            str: The rendered dashboard
        """
        # Add default values
        if 'updated_at' not in context:
            context['updated_at'] = datetime.now().isoformat()
        
        try:
            # Try to use the centralized template utilities
            from shared.template_utils import get_template
            template = get_template('dashboard_template.html')
            return template.render(**context)
        except Exception as e:
            print(f"Error using centralized template: {e}")
            # Fall back to the original implementation
            template_content = self._read_template('dashboard_template.html')
            rendered_html = self._process_jinja_syntax(template_content, context)
            return rendered_html 