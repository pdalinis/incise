"""V7 actual SDK execution with independently verified read-only intent receipts.

Prior byte expectations, strict per-case reviews and old result pools are unchanged.
"""
import mellum_kb_pi_v7 as previous
from mellum_native_receipt_v3 import native_receipt
previous.execution.base.native_receipt = native_receipt

if __name__ == '__main__':
    raise SystemExit(previous.controlled.main())
