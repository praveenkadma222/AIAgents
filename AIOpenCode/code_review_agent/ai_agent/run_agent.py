#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Entry point: interactive / one-shot code review agent CLI.

Usage:
    python run_agent.py
    python run_agent.py --root D:\\source\\MyApp
    python run_agent.py --root D:\\source\\MyApp --query "OrdersController" --out reports
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from code_review_agent.cli.app import main  # noqa: E402

if __name__ == "__main__":
    main()
