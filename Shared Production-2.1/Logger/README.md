## Logger (TextLogger for Tkinter)

Lightweight helper to write, clear, overwrite, and read from a Tkinter `Text` widget as if it were a log/console. Exposes:

- `write(message)`
- `clear()`
- `write_overwrite(message)`
- `read_input()` (prompts with "> " and returns the typed line)
- `end_test(event=None)`

### Usage
```python
from Logger import TextLogger

root = tk.Tk()
text = tk.Text(root, width=80, height=20)
text.pack(fill=tk.BOTH, expand=True)

logger = TextLogger(text)
logger.write("Hello world\n")

# optional: read a line from the user
# value = logger.read_input()

root.mainloop()
```

### Running Tests
From the project directory:

```powershell
py -m unittest -v
```

GUI integration tests are skipped by default. To run them:

```powershell
$env:RUN_GUI_TESTS = '1'
py -m unittest -v
$env:RUN_GUI_TESTS = $null
```

### Linting (pylint)
This project uses default pylint settings (no custom config). Install and run:

```powershell
py -m pip install --upgrade pip pylint
pylint Logger.py test_Logger.py
```

If you prefer custom rules, add a `.pylintrc` or a `[tool.pylint]` section in `pyproject.toml` to tune checks (e.g., naming, docstrings) or to ignore Tkinter-specific dynamic attributes. Not required for basic use.

### Notes
- `TextLogger` enables/disables the `Text` widget as needed and auto-scrolls to the end.
- `read_input()` binds `<Return>` until the input is captured.
- `end_test()` shows a message and resets the widget state.


