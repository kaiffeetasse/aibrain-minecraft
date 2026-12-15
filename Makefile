# AIBrain Toolchain — kleine, deterministische Testziele
.PHONY: test-tools

test-tools:
	python3 scripts/test_toolbox_contract.py
	python3 scripts/test_toolbox_w2.py
