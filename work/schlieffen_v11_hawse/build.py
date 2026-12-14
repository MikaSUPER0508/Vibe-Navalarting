from common import Revision
from hawse import refit
from underwater import simplify


def main():
    edit = Revision()
    simplify(edit)
    refit(edit)
    edit.write()


if __name__ == "__main__":
    main()