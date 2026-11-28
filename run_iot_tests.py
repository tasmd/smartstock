# -*- coding: utf-8 -*-
"""
SmartStock — Lanceur de Tests Automatisés IoT & Télémétrie MQTT
Responsable : Manadi Tasnime (IoT / MQTT)

Ce script exécute successivement :
1. Le test de perte de paquets à haute fréquence (Sprint 2)
2. Le benchmark de latence bout-en-bout temps réel (Sprint 4)
"""

import sys
import subprocess

def run_test(name, script_path):
    print("\n" + "=" * 65)
    print(f"  EXÉCUTION : {name}")
    print("=" * 65)
    try:
        res = subprocess.run([sys.executable, script_path], check=True)
        return res.returncode == 0
    except subprocess.CalledProcessError:
        return False

def main():
    print("*" * 65)
    print("  SMARTSTOCK — SUITE DE VALIDATION COMPLÈTE (TASNIME MANADI)")
    print("*" * 65)

    t1 = run_test("Test 1 : Étanchéité & Perte de Paquets MQTT", "tests/stress_test_packet_loss.py")
    t2 = run_test("Test 2 : Benchmark de Latence Bout-en-Bout (< 2s)", "tests/benchmark_latency.py")

    print("\n" + "*" * 65)
    print("  BILAN FINAL DE VALIDATION TECHNIQUE IoT")
    print("*" * 65)
    print(f"  • Test Perte de Paquets : {'✓ RÉUSSI' if t1 else '✗ ÉCHEC'}")
    print(f"  • Test Latence (< 2s)   : {'✓ RÉUSSI' if t2 else '✗ ÉCHEC'}")
    print("*" * 65)

if __name__ == "__main__":
    main()
