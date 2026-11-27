"""Discover official spawn-pin coverage and independent Reader regression cases.

Private host receipts, DB identities and write locks have been replaced by the
optional mechanical guard. Reader CLI and input-safety tests remain executable.
"""
from native_guard_cases import *


if __name__ == '__main__':
    unittest.main()
