import sys
import argparse
from core.BPApp import BPApp

if __name__ == "__main__":
    # 1. Setup Argument Parser
    parser = argparse.ArgumentParser(description="BP Monitor Data Collection")
    
    # Create a mutually exclusive group (cannot be both inflating and deflating)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('-i', '--inflating', action='store_true', help="Inflating Method (Ramp Up)")
    group.add_argument('-d', '--deflating', action='store_true', help="Deflating Method (Ramp Down)")

    args = parser.parse_args()

    # 2. Determine Mode
    if args.inflating:
        mode = "inflating"
        print("--- MODE: INFLATING (Ramp Up) ---")
    elif args.deflating:
        mode = "deflating"
        print("--- MODE: DEFLATING (Ramp Down) ---")

    # 3. Start App (Pass mode to BPApp)
    # We still keep the User ID input in the console for safety, or you can rely solely on the GUI dropdown.
    # For now, we'll let the GUI handle User Selection.
    
    app = BPApp(collection_mode=mode)
    app.mainloop()