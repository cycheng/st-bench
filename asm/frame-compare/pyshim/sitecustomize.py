import sys

# The venv's editable rocisa install redirects `import rocisa` to one fixed build ahead of
# PYTHONPATH. Drop that redirect so each comparison run loads the rocisa of its own build.
sys.meta_path[:] = [f for f in sys.meta_path if type(f).__name__ != "ScikitBuildRedirectingFinder"]
