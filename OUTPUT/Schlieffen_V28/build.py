"""Apply six V28 changes to the preserved V27 snapshot."""
from argparse import ArgumentParser
from pathlib import Path

from builder import Builder, OUTPUT


def main():
    parser=ArgumentParser()
    parser.add_argument("--out",type=Path,default=OUTPUT)
    args=parser.parse_args()
    import bow
    import bridge
    import platforms
    import barbettes
    import rails

    b=Builder()
    bow.apply(b)
    platforms.apply(b)
    bridge.apply(b)
    barbettes.apply(b)
    rails.apply(b)
    b.finish(args.out)
    print(f"{b.record['start_parts']} -> {b.record['total_parts']} parts")
    print("SHA-256",b.record["output_sha256"])
    for name,ids in b.record["by_role"].items():
        print(name,len(ids))


if __name__=="__main__":
    main()
