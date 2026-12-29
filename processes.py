from . import logger as lg
import subprocess
from collections import namedtuple


ProcessResults = namedtuple("ProcessResults", ["stdout", "stderr", "success"])


def run_process(command, stdin_input=None, timeout=float("inf"), encoding="utf-8", logger=None):
    with subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    ) as process:
        output = None
        command_return_code = None
        try:
            input_string = None if stdin_input is None else stdin_input.encode(encoding)
            output = process.communicate(input_string, timeout=timeout)
            command_return_code = process.returncode
        except subprocess.TimeoutExpired as e:
            lg.Logger.log(f"Failed to communicate with process (timeout: {timeout}): {command}", logger)
            process.kill()
            return ProcessResults("", "", False)
        out = output[0].decode(encoding)
        err = output[1].decode(encoding)

        return ProcessResults(out, err, True)