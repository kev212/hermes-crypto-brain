.PHONY: install test demo run docker-up docker-down clean

install:
	pip install -r requirements.txt

test:
	cd $(CURDIR) && python tests/test_smoke.py

demo:
	cd $(CURDIR) && python -m examples.run_demo

run:
	cd $(CURDIR) && python -m src.orchestrator

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

clean:
	find . -name "__pycache__" -type d -exec rm -rf {} +
	find . -name "*.pyc" -delete
	rm -rf .pytest_cache .mypy_cache .ruff_cache
