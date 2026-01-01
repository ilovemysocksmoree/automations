import itertools
import os

# Define the input and output files
FILE_A = "mal.txt"
FILE_B = "nonmal.txt"
OUTPUT_FILE = "combined.txt"

def interleave_files(file_a, file_b, output_file):
    """Reads lines from two files and writes them interleaved to a third file."""
    
    # Check if both input files exist
    if not os.path.exists(file_a) or not os.path.exists(file_b):
        print(f"Error: One or both input files ('{file_a}' and '{file_b}') not found.")
        print("Please ensure both files exist and try again.")
        return

    print(f"Interleaving lines from '{file_a}' and '{file_b}' into '{output_file}'...")
    
    try:
        with open(file_a, 'r') as f_a, open(file_b, 'r') as f_b, open(output_file, 'w') as f_out:
            # zip_longest handles files of unequal length, filling missing lines with None
            # We use an empty string "" instead of None for easier output
            for line_a, line_b in itertools.zip_longest(f_a, f_b, fillvalue=""):
                
                # Write line from A, stripping trailing newline if it exists
                # We add our own newline to ensure proper spacing
                f_out.write(line_a.rstrip('\n'))
                f_out.write('\n')
                
                # Write line from B, stripping trailing newline if it exists
                f_out.write(line_b.rstrip('\n'))
                f_out.write('\n')

        print("---")
        print(f"✅ Done! The alternating content is in '{output_file}'.")
        print(f"Preview of '{output_file}':")
        print("--------------------------")
        
        # Print the contents of the resulting file
        with open(output_file, 'r') as f_out:
            print(f_out.read())
            
    except Exception as e:
        print(f"An error occurred: {e}")

# Run the function
interleave_files(FILE_A, FILE_B, OUTPUT_FILE)