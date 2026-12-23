import contextlib
import io
import os
import tempfile

from payday import store
from payday.__main__ import main


class FakeBank:
    def __init__(self):
        self.sent = []

    def send(self, worker, cents, key):
        self.sent.append((worker, cents, key))
        return {"status": "accepted"}


@contextlib.contextmanager
def workspace():
    """A clean PAYDAY_HOME for one test."""
    with tempfile.TemporaryDirectory() as d:
        old = os.environ.get("PAYDAY_HOME")
        os.environ["PAYDAY_HOME"] = d
        db = store.connect()
        store.migrate(db)
        try:
            yield d, db
        finally:
            db.close()
            if old is None:
                del os.environ["PAYDAY_HOME"]
            else:
                os.environ["PAYDAY_HOME"] = old


def cli(*argv, client=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv), client=client)
    return code, out.getvalue()


def sheet(d, *rows):
    path = os.path.join(d, "sheet.csv")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("Worker,Week,Project,Hours,Rate\n")
        fh.writelines(",".join(r) + "\n" for r in rows)
    return path
