"""SQL Optimisation Assistant — static SQL anti-pattern analysis with optional GenAI rewrites."""
from .analyzer import Analyzer, build_engine
from .models import AnalysisResult, Finding, Severity
from .rules import DEFAULT_RULES, Rule, RuleEngine

__version__ = "0.1.0"
__all__ = ["Analyzer", "build_engine", "AnalysisResult", "Finding", "Severity",
           "DEFAULT_RULES", "Rule", "RuleEngine", "__version__"]
