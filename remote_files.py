import subprocess
import pathlib
from . import logger as lg
from . import processes as pr


# Utilities focusing on using an external SSH process
# These operations have been tested on Windows with Raspberry Pi OS on the remote machine
class ProcessSSH:

    TIMEOUT = 10

    failureMessages = {
        "LINUX_NO_EXIST": "No such file or directory",
        "WINDOWS_NO_EXIST": "Cannot find path"
    }


    def __init__(self, user, host, timeout=TIMEOUT, logger=None):
        self.user = user
        self.host = host
        self.timeout = timeout
        self.logger = logger

        # Set instance methods
        self.copy_to_remote = self.__inst_copy_to_remote
        self.copy_from_remote = self.__inst_copy_from_remote
        self.delete = self.__inst_delete
        self.ls = self.__inst_ls
        self.mkdir = self.__inst_mkdir
        self.exists = self.__inst_exists
        self.is_file = self.__inst_is_file
        self.is_dir = self.__inst_is_dir
        self.last_modified = self.__inst_last_modified
        self.last_accessed = self.__inst_last_accessed
        self.target_sizes = self.__inst_target_sizes
        self.target_size = self.__inst_target_size
        self.free_space = self.__inst_free_space


    def set_logger(self, logger):
        self.logger = logger


    @staticmethod
    def __is_failure(string):
        for name, message in ProcessSSH.failureMessages.items():
            if message in string:
                return True
        return False


    @staticmethod
    def __prep_filename(path, slash_spaces=False):
        result = str(path).replace("\\", "/")
        if slash_spaces:
            return result.replace(" ", r"\ ")
        return result


    @staticmethod
    def __run_process(command, stdin_input=None, timeout=TIMEOUT, logger=None):
        lg.Logger.log(f"Command: {command}", logger)
        if stdin_input is not None:
            lg.Logger.log(f"stdin: {stdin_input}", logger)
        result = pr.run_process(command, stdin_input, timeout, "utf-8", logger)
        lg.Logger.log(f"Result (stdout): {result.stdout}", logger)
        if ProcessSSH.__is_failure(result.stderr):
            lg.Logger.log(f"Command failed: {command}", logger)
            lg.Logger.log(result.stderr.strip("\n"), logger)
            result = pr.ProcessResults(result.stdout, result.stderr, False)
        return result


    @staticmethod
    def __run_ssh_process(user, host, command, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__run_process(
            ["ssh", f"{user}@{host}", "bash -s"], command, timeout, logger
        )


    @staticmethod
    def copy_to_remote(user, host, src, dest, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__run_process(
            f"scp -r \"{src}\" {user}@{host}:\"{dest}\"",
            None,
            timeout,
            logger
        ).success


    @staticmethod
    def copy_from_remote(user, host, src, dest, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__run_process(
            f"scp -r {user}@{host}:\"{src}\" \"{dest}\"",
            None,
            timeout,
            logger
        ).success


    @staticmethod
    def delete(user, host, path, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__run_ssh_process(
            user,
            host,
            f"rm -r \"{ProcessSSH.__prep_filename(path)}\"",
            timeout,
            logger
        ).success


    @staticmethod
    def ls(user, host, path, timeout=TIMEOUT, logger=None):
        filenames = ProcessSSH.__run_ssh_process(
            user,
            host,
            f"ls \"{ProcessSSH.__prep_filename(path)}\"",
            timeout,
            logger
        ).stdout.strip("\n").split("\n")
        return [pathlib.Path(path, x) for x in filenames]


    @staticmethod
    def mkdir(user, host, path, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__run_process(
            user,
            host,
            f"mkdir \"{ProcessSSH.__prep_filename(path)}\"",
            timeout,
            logger
        ).success


    @staticmethod
    def __file_test(user, host, option, path, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__run_ssh_process(
            user,
            host,
            f"[[ -{option} \"{ProcessSSH.__prep_filename(path)}\" ]] && echo True",
            timeout,
            logger
        ).stdout.strip("\n") == "True"


    @staticmethod
    def exists(user, host, path, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__file_test(user, host, "e", path, timeout, logger)


    @staticmethod
    def is_file(user, host, path, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__file_test(user, host, "f", path, timeout, logger)


    @staticmethod
    def is_dir(user, host, path, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__file_test(user, host, "d", path, timeout, logger)


    @staticmethod
    def __stat(user, host, option, path, exclusions=None, timeout=TIMEOUT, logger=None):
        condition = ""
        if exclusions is not None and len(exclusions) > 0:
            condition += " \\("
            for i, exclusion in enumerate(exclusions):
                condition += f" -not -wholename \"*{ProcessSSH.__prep_filename(exclusion)}*\" "
                if i != len(exclusions) - 1:
                    condition += "-and"
            condition += "\\)"

        result = ProcessSSH.__run_ssh_process(
            user,
            host,
            f"find \"{ProcessSSH.__prep_filename(path)}\" -type f{condition} -exec stat \\" + "{}" + f" -c=\"%{option}\" \\; | sort -n -r | head -n 1",
            timeout,
            logger
        ).stdout.strip("\n").strip("=")
        try:
            return int(result)
        except ValueError as e:
            lg.Logger.log(f"Cannot convert \"{result}\" to int", logger)
            return float("-inf")


    @staticmethod
    def last_modified(user, host, path, exclusions=None, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__stat(user, host, "Y", path, exclusions, timeout, logger)


    @staticmethod
    def last_accessed(user, host, path, exclusions=None, timeout=TIMEOUT, logger=None):
        return ProcessSSH.__stat(user, host, "X", path, exclusions, timeout, logger)


    @staticmethod
    def target_sizes(user, host, paths, timeout=TIMEOUT, logger=None):
        if len(paths) == 0:
            return []
        sizes = ProcessSSH.__run_ssh_process(
            user,
            host,
            f"du -sb {" ".join([f"\"{ProcessSSH.__prep_filename(x)}\"" for x in paths])} | cut -f1",
            timeout,
            logger
        ).stdout.strip("\n").split("\n")
        return [int(x) for x in sizes]


    @staticmethod
    def target_size(user, host, path, timeout=TIMEOUT, logger=None):
        return ProcessSSH.target_sizes(user, host, [path], timeout, logger)[0]


    @staticmethod
    def free_space(user, host, path, timeout=TIMEOUT, logger=None):
        space = ProcessSSH.__run_ssh_process(
            user,
            host,
            f"df -B1 --output=avail \"{ProcessSSH.__prep_filename(path)}\" | tail -n 1",
            timeout,
            logger
        ).stdout.strip("\n")
        return int(space)


    def __get_timeout(self, timeout):
        return self.timeout if timeout is None else timeout


    def __inst_copy_to_remote(self, src, dest, timeout=None):
        return ProcessSSH.copy_to_remote(self.user, self.host, src, dest, self.__get_timeout(timeout), self.logger)


    def __inst_copy_from_remote(self, src, dest, timeout=None):
        return ProcessSSH.copy_from_remote(self.user, self.host, src, dest, self.__get_timeout(timeout), self.logger)


    def __inst_delete(self, path, timeout=None):
        return ProcessSSH.delete(self.user, self.host, path, self.__get_timeout(timeout), self.logger)


    def __inst_ls(self, path, timeout=None):
        return ProcessSSH.ls(self.user, self.host, path, self.__get_timeout(timeout), self.logger)


    def __inst_mkdir(self, path, timeout=None):
        return ProcessSSH.mkdir(self.user, self.host, path, self.__get_timeout(timeout), self.logger)


    def __inst_exists(self, path, timeout=None):
        return ProcessSSH.exists(self.user, self.host, path, self.__get_timeout(timeout), self.logger)


    def __inst_is_file(self, path, timeout=None):
        return ProcessSSH.is_file(self.user, self.host, path, self.__get_timeout(timeout), self.logger)


    def __inst_is_dir(self, path, timeout=None):
        return ProcessSSH.is_dir(self.user, self.host, path, self.__get_timeout(timeout), self.logger)


    def __inst_last_modified(self, path, exclusions=None, timeout=None):
        return ProcessSSH.last_modified(self.user, self.host, path, exclusions, self.__get_timeout(timeout), self.logger)


    def __inst_last_accessed(self, path, exclusions=None, timeout=None):
        return ProcessSSH.last_accessed(self.user, self.host, path, exclusions, self.__get_timeout(timeout), self.logger)


    def __inst_target_sizes(self, paths, timeout=None):
        return ProcessSSH.target_sizes(self.user, self.host, paths, self.__get_timeout(timeout), self.logger)


    def __inst_target_size(self, path, timeout=None):
        return ProcessSSH.target_size(self.user, self.host, path, self.__get_timeout(timeout), self.logger)


    def __inst_free_space(self, path, timeout=None):
        return ProcessSSH.free_space(self.user, self.host, path, self.__get_timeout(timeout), self.logger)