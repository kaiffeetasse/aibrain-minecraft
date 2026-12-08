#!/usr/bin/env python3
"""AC2 run: B1 with the deterministic skill, 10 repetitions, one log file."""
import sys
sys.path.insert(0, '/home/kai/workspace/minecraft-aibrain/scripts')
import bench

args = ['--task', 'B1-wood-10', '--reps', '10', '--variant', 'skill', '--lang', 'mix']
sys.argv = ['bench.py'] + args
bench.main()
