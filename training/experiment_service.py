"""Launch a filed experiment as a durable workstation user service."""
import argparse
import json
import socket
import subprocess
import sys
from training import wiki_gate as gate


def launch(rid, runtime_seconds):
    gate.require_execution_host()
    gate.require_pipeline_running()
    if not 1 <= runtime_seconds <= 604800:
        raise ValueError('Runtime cap must be between 1 second and 7 days')
    root = gate.ROOT
    with gate.locked(root):
        record = gate.validate_ready(root, gate.state(root), rid)
        # validate_ready validates the ID/command, but unit names have their own
        # deliberately narrower alphabet.
        if not gate.re.fullmatch(r'MY-\d+', rid):
            raise ValueError('Expected MY-NNNN')
        unit = f'personal-mycelium-{rid.lower().replace("-", "")}.service'
        area = root / '.lab/services'
        area.mkdir(parents=True, exist_ok=True)
        log = area / f'{rid}.log'
        command = [sys.executable, '-m', 'training.wiki_gate', 'run', '--id', rid]
        service_command = ['systemd-run', '--user', '--collect', f'--unit={unit}',
                           f'--property=RuntimeMaxSec={runtime_seconds}',
                           '--property=TimeoutStopSec=20', f'--property=WorkingDirectory={root}',
                           f'--property=StandardOutput=append:{log}',
                           f'--property=StandardError=append:{log}', '--', *command]
        receipt_path = root / '.lab/operations' / f'{rid}-workstation-launch.json'
        if receipt_path.exists():
            raise ValueError(f'Launch already recorded; inspect {receipt_path}, do not relaunch')
        receipt = {'experiment_id': rid, 'host': socket.gethostname(), 'unit': unit,
                   'command': command, 'service_command': service_command,
                   'runtime_max_seconds': runtime_seconds, 'log': str(log),
                   'prepared_at': gate.now(), 'phase': 'prepared',
                   'completion_check': ['systemctl', '--user', 'show', unit],
                   'plan_sha256': record['page_sha256']}
        gate.durable(receipt_path, gate.encoded(receipt))
        result = subprocess.run(service_command, capture_output=True, text=True)
        receipt.update(phase='launched' if result.returncode == 0 else 'launch_failed',
                       stdout=result.stdout, stderr=result.stderr, returncode=result.returncode)
        gate.durable(receipt_path, gate.encoded(receipt))
        if result.returncode:
            raise RuntimeError(result.stderr)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--id', required=True)
    parser.add_argument('--runtime-seconds', type=int, required=True)
    args = parser.parse_args()
    print(json.dumps(launch(args.id, args.runtime_seconds), indent=2))
