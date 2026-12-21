"""python3 check.py <check> <file>: the same tool as the trustlayer-evals command, for a cloned repo.
Everything is in trustlayer_evals.py.
"""
import sys

import trustlayer_evals

if __name__ == "__main__":
    sys.exit(trustlayer_evals.main())
sys.modules[__name__] = trustlayer_evals
