"""Enable running as: python -m pr_review_agent"""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
