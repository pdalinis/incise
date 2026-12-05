"""V5 strict audit extended only for genuine unchanged intent-clarification receipts."""
import mellum_kb_audit_v5 as previous
import mellum_kb_pi_v4 as execution
from mellum_native_receipt_v3 import native_receipt
previous.native_receipt = native_receipt
execution.native_receipt = native_receipt
audit = previous.audit

def __getattr__(name):
    return getattr(previous, name)

if __name__ == '__main__':
    previous.main()
