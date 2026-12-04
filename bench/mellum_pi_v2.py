"""Native Pi diagnostic with actual SDK terminal-event accounting; v1 remains frozen."""
import mellum_pi_v1 as prior
from mellum_native_receipt_v1 import native_receipt


def main():
    original_call = prior.host.call_worker
    original_run = prior.host.run_one

    def call_worker(args, request):
        # This pre-existing worker differs only by recording tool_execution_end events.
        args.worker = str(prior.ROOT / 'bench/sensenova_native_trial.mjs')
        return original_call(args, request)

    def run_one(*args):
        row, graded = original_run(*args)
        receipt = native_receipt(row)
        row['native_completion'] = receipt
        row['workflow_pass'] = graded['outcome'] == 'correct' and not row.get('capped') and not row.get('error') and (
            receipt is not None or bool(row.get('final_content', '').strip()))
        row['completion_source'] = 'verified-sdk-tool-result' if receipt else 'model-reply'
        row['reply_review'] = 'verified tool receipt' if receipt else 'requires independent factuality review'
        return row, graded

    prior.host.call_worker = call_worker
    prior.host.run_one = run_one
    prior.main()


if __name__ == '__main__':
    main()
