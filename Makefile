.PHONY: setup test mutate states grade

setup:
pip install -e . pytest
cd states_rs && cargo build --release && cd ..

test:
pytest -q tests

mutate:
$env:PYTHONPATH = (Get-Location).Path; python tools\mutate.py

states:
$env:PYTHONPATH = (Get-Location).Path; python tools\diff_states.py "states_rs\target\release\states_rs.exe"

grade:
python -m crashlab.grade --cand submissions\t1_model_a.py
