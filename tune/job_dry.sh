# Dry run: does it learn 20 pages by heart, how fast is it, how much memory does it take, with and without the vision layers.
. /workspace/code/tune/job_common.sh
T="python -u -m tune.train --model W --data data --manifest data/manifests/train.jsonl"
$T --out out/overfit --overfit 20 --steps 45 --every 45 --lr 2e-4
$T --out out/speed_vision --steps 6 --held-out 2 --every 100 --vision-from 12
rm -rf out/speed_vision/pakka*
