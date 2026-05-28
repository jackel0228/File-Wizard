import os
import sys

root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(root, "src"))

from file_wizard import main

if __name__ == "__main__":
    main.main()
