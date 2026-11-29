"""Comparaciones de un solo factor con la referencia común del paso 6."""
import argparse
import sys
from pathlib import Path
from datos import D3, FILES, dataset

sys.path.insert(0,str(D3.parent/"fase2"))
from entrenar import train_adapter


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("variant",choices=list("CDEF"))
    cli.add_argument("reference",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--base-local",type=Path)
    args=cli.parse_args()
    train,valid=dataset(args.variant)
    minimum=20 if args.variant=="F" else 22
    train_adapter(args, train, valid, 3e-4 if args.variant=="D" else 1e-4, 4,
                  lambda layer,name: layer>=minimum and ".w2." in name, FILES)
