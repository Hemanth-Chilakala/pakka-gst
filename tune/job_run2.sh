# Run 2: goes on from the adapter of run 1 (in the data folder as init/), on the folder made by tune/mix.py.
. /workspace/code/tune/job_common.sh
python -u -m tune.train --model W --data data --manifest data/manifests/train.jsonl --watch data/manifests/old.jsonl data/manifests/new.jsonl --init data/init --out out/run2 --name pakka-v2b --epochs 1 --lr 1e-4 --every 270 --hours 2.45
