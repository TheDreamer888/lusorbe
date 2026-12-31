"""Credenciais efémeras exclusivas do processo de testes."""
import os

from src.key_policy import API_KEYS, generate

os.environ.update(generate(API_KEYS))
