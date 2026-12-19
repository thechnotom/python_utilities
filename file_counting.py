# Utilities for counting files

from . import files
from collections import namedtuple
from functools import cmp_to_key
from pathlib import Path


DELIMITER = "_"


RelevantBackupPaths = namedtuple("RelevantBackupPaths", ["first", "last", "next"])


class Components:
    pre_count = ""
    count_str = ""
    count = None
    post_count = ""

    def __init__(self, pre_count="", count_str="", post_count="", base_path=None):
        self.pre_count = pre_count
        self.count_str = count_str
        self.post_count = post_count
        self.base_path = base_path

    @staticmethod
    def from_src_and_count(source_name, count):
        result = Components()
        if files.is_file_from_filename(source_name):
            result.pre_count = files.remove_extension(files.path_to_leaf(source_name))
        else:
            result.pre_count = files.path_to_leaf(source_name)
        result.pre_count = f"{result.pre_count}{DELIMITER}"
        result.count_str = str(count)
        if files.is_file_from_filename(source_name):
            result.post_count = f".{files.get_extension(source_name)}"
        return result

    def compose(self):
        return Path(f"{self.pre_count}{self.count_str}{self.post_count}")

    def compose_path(self):
        return files.concat_path_comps_as_path(self.base_path, self.compose())

    def __change_count(self, function):
        self.count = function(self.count)
        self.count_str = f"{self.count}"

    def increment(self):
        self.__change_count(lambda x: x + 1)

    def decrement(self):
        self.__change_count(lambda x: x - 1)

    def __str__(self):
        return f"pre_count: {self.pre_count}\ncount: {self.count_str}\npost_count: {self.post_count}\nbase_path: {self.base_path}"


def decompose(string, base_path=None):
    result = Components()
    result.base_path = base_path
    i = string.rfind(DELIMITER)
    if DELIMITER == "":
        i = 0
    if DELIMITER is not None:
        result.pre_count = string[:i + len(DELIMITER)]

    count_str = ""
    for char in string[i + len(DELIMITER):]:
        try:
            int(char)
            count_str += char
        except ValueError:
            break

    result.count_str = count_str
    try:
        result.count = int(count_str)
    except ValueError:
        return None

    result.post_count = string[i + len(DELIMITER) + len(count_str):]

    return result


def compose(components):
    return components.compose()


def compose_path(components):
    return components.compose_path()


# Get Compoenents object of the single path that most matches the compare function
def get_path_components(paths, compare):
    if len(paths) == 0:
        return None
    result = decompose(paths[0].name, paths[0].parent)
    for path in paths:
        curr = decompose(path.name, path.parent)
        if compare(curr.count, result.count):
            result = curr
    return result


def get_path(paths, compare):
    return compose_path(get_path_components(paths, compare))


def get_first(paths):
    return get_path(paths, lambda x, y: x < y)


def get_last(paths):
    return get_path(paths, lambda x, y: x > y)


def get_next(paths):
    temp = get_path_components(paths, lambda x, y: x > y)
    temp.increment()
    return compose_path(temp)


def compare_backup_filenames(str1, str2):
    return decompose(str1).count - decompose(str2).count


def compare_backup_paths(path1, path2):
    return compare_backup_filenames(path1.name, path2.name)


def get_backup_paths(source, all_backup_dir_content_paths, do_sorting=False):
    if all_backup_dir_content_paths is None:
        return None
    backup_paths = [x for x in all_backup_dir_content_paths if is_backup(source, x.name)]
    if do_sorting:
        return sorted(backup_paths, key=cmp_to_key(compare_backup_paths))
    return backup_paths


def get_backup_names(source, all_backup_dir_content_paths, do_sorting=False, do_full_path=False):
    paths = get_backup_paths(source, all_backup_dir_content_paths, do_sorting)
    if do_full_path:
        return [str(x) for x in paths]
    return [x.name for x in paths]


def is_backup(source, backup):
    backup_name = backup
    if isinstance(backup, Path):
        backup_name = backup.name
    body = backup_name
    source_name = source
    if isinstance(source, Path):
        source_name = source.name
    if files.is_file_from_filename(source_name):
        body = files.remove_extension(backup_name)
    delimiter_index = body.rfind(DELIMITER)
    if delimiter_index < 0:
        return False
    body = body[:delimiter_index]
    if files.is_file_from_filename(source_name):
        return files.path_to_leaf(source_name) == f"{body}.{files.get_extension(backup_name)}"
    return files.path_to_leaf(source_name) == f"{body}"


def get_relevant_backup_paths(src, backup_paths, backup_dir):
    if len(backup_paths) < 1:
        return RelevantBackupPaths(
            None,
            None,
            files.concat_path_comps_as_path(backup_dir, (Components.from_src_and_count(src.name, 0).compose()))
        )

    return RelevantBackupPaths(
        get_first(backup_paths),
        get_last(backup_paths),
        get_next(backup_paths)
    )