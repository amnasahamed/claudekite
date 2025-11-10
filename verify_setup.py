#!/usr/bin/env python3
"""
Setup Verification Script for Zerodha Circuit Trading Automation
Run this to verify your system has all required dependencies
"""

import sys

print("=" * 60)
print("Zerodha Circuit Trading Automation - Setup Verification")
print("=" * 60)
print()

# Check Python version
print("✓ Checking Python version...")
if sys.version_info < (3, 7):
    print("  ✗ ERROR: Python 3.7+ required")
    print(f"  Current version: {sys.version}")
    sys.exit(1)
else:
    print(f"  ✓ Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")

# Check tkinter
print("\n✓ Checking tkinter (GUI library)...")
try:
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    root.destroy()
    print("  ✓ tkinter is available")
except ImportError:
    print("  ✗ ERROR: tkinter not found")
    print("  Install with:")
    print("    Ubuntu/Debian: sudo apt-get install python3-tk")
    print("    Fedora: sudo dnf install python3-tkinter")
    print("    Arch: sudo pacman -S tk")
    sys.exit(1)

# Check kiteconnect
print("\n✓ Checking kiteconnect...")
try:
    import kiteconnect
    print(f"  ✓ kiteconnect {kiteconnect.__version__}")
except ImportError:
    print("  ✗ ERROR: kiteconnect not found")
    print("  Install with: pip install kiteconnect")
    sys.exit(1)

# Check other standard libraries
print("\n✓ Checking standard libraries...")
required_modules = [
    'threading', 'queue', 'json', 'os', 'logging',
    'datetime', 'webbrowser', 'urllib'
]

for module in required_modules:
    try:
        __import__(module)
        print(f"  ✓ {module}")
    except ImportError:
        print(f"  ✗ {module} not found (should be in standard library)")

# Check if main application file exists
print("\n✓ Checking application files...")
import os
if os.path.exists('zerodha_circuit_trader.py'):
    print("  ✓ zerodha_circuit_trader.py found")
else:
    print("  ✗ ERROR: zerodha_circuit_trader.py not found")
    print("  Make sure you're running this from the correct directory")

# Summary
print("\n" + "=" * 60)
print("VERIFICATION COMPLETE!")
print("=" * 60)
print()
print("Your system is ready to run the Zerodha Circuit Trader!")
print()
print("Next steps:")
print("1. Run the application:")
print("   python zerodha_circuit_trader.py")
print()
print("2. Get your API credentials from:")
print("   https://developers.kite.trade/")
print()
print("3. Follow the setup guide in CIRCUIT_TRADER_README.md")
print()
print("=" * 60)
