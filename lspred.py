#!/usr/bin/env python3
""" Lifestyle predictor """

import pandas as pd
import argparse
import os
import sys
from typing import NamedTuple, TextIO, List

os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

import tensorflow as tf

MODEL_FILE = 'lspred_15_2_21.h5'
MODEL_DOI = 'https://doi.org/10.5281/zenodo.4541621'


class Args(NamedTuple):
    """ Command-line arguments """
    files: List[TextIO]
    file_format: str
    model: str
    outfile: str


def get_args():
    """ Get command-line arguments """

    parser = argparse.ArgumentParser(
        description='Predict lifestyle',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)

    parser.add_argument('file',
                        metavar='FILE',
                        type=argparse.FileType('rt'),
                        nargs='+',
                        help='Input genome-properties file(s)')

    parser.add_argument('-f',
                        '--format',
                        help='Output format',
                        metavar='format',
                        choices=['tsv', 'csv', 'xlsx', 'html'],
                        default='tsv')

    parser.add_argument('-m',
                        '--model',
                        help='Trained model file',
                        metavar='FILE',
                        type=str,
                        default=MODEL_FILE)

    parser.add_argument('-o',
                        '--outfile',
                        help='Output file',
                        metavar='FILE',
                        type=str,
                        default='out.tsv')

    args = parser.parse_args()

    return Args(files=args.file,
                file_format=args.format,
                model=args.model,
                outfile=args.outfile)


def find_model(path: str) -> str:
    """ Locate the trained model, looking next to this script as well """

    candidates = [path, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     path)]

    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate

    sys.exit(f'Model file "{path}" not found. The trained model is not part of '
             f'this repository, download it from {MODEL_DOI} and place it in '
             'this directory, or point to it with --model.')


def main() -> None:

    classes = ["saprotroph", "necrotroph", "hemibiotroph", "biotroph"]
    args = get_args()

    model_file = find_model(args.model)

    # The genome-properties tables repeat some step names, so the columns are
    # built by position rather than by index alignment: every input file has to
    # list the same properties in the same order for the values to line up with
    # the features the model was trained on.
    steps = None
    names = []
    values = []
    for i in args.files:
        t = pd.read_csv(i, sep="\t", usecols=["step_name", "step_value"])
        if steps is None:
            steps = t["step_name"].tolist()
        elif t["step_name"].tolist() != steps:
            sys.exit(f'"{i.name}" lists different genome properties than '
                     f'"{args.files[0].name}". All input files must come from '
                     'the same genome-properties version.')
        names.append(os.path.basename(i.name).split("TABLE_")[-1].split(".")[0])
        values.append(t["step_value"].to_numpy())

    x_t = pd.DataFrame(values, index=names, columns=steps)

    # compile=False: the saved optimizer and loss configuration is no longer
    # readable by Keras 3, and prediction does not need them.
    model = tf.keras.models.load_model(model_file, compile=False)

    expected = model.input_shape[-1]
    if x_t.shape[1] != expected:
        sys.exit(f'The input files have {x_t.shape[1]} genome properties but '
                 f'the model expects {expected}. All input files must come '
                 'from the same genome-properties version and contain the same '
                 'rows.')

    pred = model.predict(x_t.to_numpy(dtype="float32"))

    p = pd.DataFrame(pred)
    p.columns = classes
    p.index = x_t.index

    print(p)

    output = os.path.splitext(args.outfile)[0] + "." + args.file_format

    if args.file_format == 'tsv':
        p.to_csv(output, sep='\t')
    elif args.file_format == 'csv':
        p.to_csv(output)
    elif args.file_format == 'html':
        p.to_html(output)
    else:
        try:
            p.to_excel(output)
        except ImportError:
            sys.exit('Writing xlsx needs the openpyxl package: '
                     'pip install openpyxl, or choose another format with -f.')

    print("Output file written to " + output)


if __name__ == '__main__':
    main()