# AIBrain Toolchain — kleine, deterministische Testziele
.PHONY: test-tools test-mcdo

test-tools:
	python3 scripts/test_toolbox_contract.py
	python3 scripts/test_toolbox_w2.py

test-mcdo:
	python3 scripts/test_mcdo.py
