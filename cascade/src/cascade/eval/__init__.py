"""Evaluation scripts for the paper's §5 (Evaluation).

    cascade.eval.ablation   does each forwarded fact (K->widening, K->fuzzer
                            dictionary, Tier1 alarms->focus) measurably help
                            the tier that receives it?
    cascade.eval.runtime    what does the cascade's early exit save, compared
                            to running every tier on every query?
"""
