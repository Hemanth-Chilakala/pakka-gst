# Run 1: language model and connector, one pass over the 2,500 pages (40 of them held back to watch the loss).
. /workspace/code/tune/job_common.sh
python -u -m tune.train --model W --data data --manifest data/manifests/train.jsonl --out out/run1 --name pakka-v2a --epochs 1 --lr 2e-4 --every 154 --hours 2.05
