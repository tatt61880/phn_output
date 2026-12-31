PYTHON ?= python

all: node_modules/.package-lock.json
	npm run lint
	npm test
	cd codes && $(PYTHON) -B phn_output.test.py --disable_warnings

.PHONY: all

node_modules/.package-lock.json: package.json package-lock.json
	npm ci
