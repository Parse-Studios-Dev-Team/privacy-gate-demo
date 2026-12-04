"""A small, self-contained demo of local tokenization before a model call."""

from .tokenizer import Tokenizer
from .mock_model import ask_model

__all__ = ["Tokenizer", "ask_model"]
