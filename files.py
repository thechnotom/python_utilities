import os
import shutil
import json
import pathlib
from . import logger as lg


def import_json(filename):
    lines = None
    try:
        with open(filename, "r") as f:
            lines = f.readlines()
    except FileNotFoundError as e:
        return None
    return json.loads("".join(lines))


def create_file(filename, string=None, create_directories=False):
    if create_directories:
        try:
            pathlib.Path(filename).parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            return False

    with open(filename, "w") as f:
        f.write(string if string is not None else "")

    return True


def clear_file(filename):
    create_file(filename, "")


def target_exists(target):
    if isinstance(target, pathlib.Path):
        return target.exists()
    return False if target is None else os.path.exists(target)


def get_file_size(target):
    return os.path.getsize(target)


def is_file_from_filename(target):
    return target.rfind(".") >= 0


def find_last_slash(string):
    return max(string.rfind("\\"), string.rfind("/"))


def path_to_leaf(string):
    return string[find_last_slash(string) + 1:]


def remove_path_leaf(string):
    slash_index = find_last_slash(string)
    if slash_index >= 0:
        return string[:find_last_slash(string)]
    else:
        return "."


def get_directory_size(target):
    size = 0
    for dirpath, dirnames, filenames in os.walk(target):
        size += sum(get_file_size(os.path.join(dirpath, filename)) for filename in filenames)
    return size


def get_target_size(target):
    if isinstance(target, str):
        target = pathlib.Path(target)
    if target.is_file():
        return get_file_size(target)
    elif target.is_dir():
        return get_directory_size(target)


def copy(source, destination, logger=None):
    if not target_exists(source):
        lg.Logger.log(f"Source \"{source}\" does not exist", logger)
        return False

    if os.path.isfile(source):
        lg.Logger.log(f"Copying source file \"{source}\" to \"{destination}\"", logger)
        return copy_file(source, destination, logger)
    else:
        lg.Logger.log(f"Copying source directory \"{source}\" to \"{destination}\"", logger)
        return copy_dir(source, destination, logger)


def copy_file(source, destination, logger=None):
    try:
        shutil.copy2(source, destination)
        return True
    except IOError as e:
        lg.Logger.log(f"Error copying \"{source}\" to \"{destination}\"", logger)
        lg.Logger.log(f"IOError: {str(e)}", logger, "error")
    except shutil.SameFileError as e:
        lg.Logger.log(f"Same file error while \"{source}\" to \"{destination}\"", logger)
    except Exception as e:
        lg.Logger.log(f"Unknown error copying \"{source}\" to \"{destination}\"", logger)
        lg.Logger.log(f"Exception: {str(e)}", logger)
    return False


def copy_dir(source, destination, logger=None):
    try:
        shutil.copytree(source, destination)
        return True
    except FileExistsError as e:
        lg.Logger.log(f"File in directory already exists while copying \"{source}\" to \"{destination}\"", logger)
        lg.Logger.log(f"FileExistsError: {str(e)}", logger)
    except Exception as e:
        lg.Logger.log(f"Error copying \"{source}\" to \"{destination}\"", logger)
        lg.Logger.log(f"Exception: {str(e)}", logger)
    return False


def remove_extension(filename):
    return filename[:filename.find(".")]


def get_all_item_paths(directory, include_directory=False):
    directory_path = pathlib.Path(directory)
    if not directory_path.exists():
        return None
    return list(directory_path.iterdir())


def path_list_to_string_list(paths, include_directory=True):
    if include_directory:
        return [str(x) for x in paths]
    return [x.name for x in paths]


def get_extension(filename):
    return filename[filename.find(".") + 1:]


def delete(target, logger=None):
    if isinstance(target, str):
        target = pathlib.Path(target)
    if target.is_file():
        return delete_file(str(target), logger)
    elif target.is_dir():
        return delete_dir(str(target), logger)


def delete_file(path, logger=None):
    try:
        os.remove(str(path))
        return True
    except Exception as e:
        lg.Logger.log(f"Failed to delete file \"{path}\"", logger)
        lg.Logger.log(f"Exception: {str(e)}", logger)
        return False


def delete_dir(path, logger=None):
    try:
        shutil.rmtree(str(path))
        return True
    except Exception as e:
        lg.Logger.log(f"Failed to delete directory \"{path}\"", logger)
        lg.Logger.log(f"Exception: {str(e)}", logger)
    return False


def get_timestamp(target, log_timestamps_after=None, logger=None):
    try:
        timestamp = os.path.getmtime(target)
        if log_timestamps_after is not None and timestamp > log_timestamps_after:
            lg.Logger.log(f"{timestamp}: \"{target}\"", logger)
        return timestamp
    except OSError as e:
        return None


def __filename_excluded(filename, exclusions):
    return exclusions is not None and len([x for x in exclusions if x in filename]) > 0


def last_modified_dir(filename, exclusions=None, ignore_directories=False, log_timestamps_after=None, logger=None):
    latest = float("-inf")
    for root, dirs, files in os.walk(filename):
        if not ignore_directories:
            root_m_time = get_timestamp(root, log_timestamps_after, logger)
            if root_m_time > latest:
                latest = root_m_time
        for file in files:
            full_filename = f"{root}/{file}"
            file_m_time = float("-inf")
            if not __filename_excluded(full_filename, exclusions):
                file_m_time = get_timestamp(full_filename, log_timestamps_after, logger)
            if file_m_time > latest:
                latest = file_m_time
    return latest


def last_modified(target, exclusions=None, ignore_directories=False, log_timestamps_after=None, logger=None):
    if not target_exists(target):
        return float("-inf")
    if os.path.isfile(target):
        if not __filename_excluded(target, exclusions):
            return get_timestamp(target, log_timestamps_after, logger)
        return float("-inf")
    else:
        return last_modified_dir(target, exclusions, ignore_directories, log_timestamps_after, logger)


def create_directory(directory):
    try:
        pathlib.Path(directory).mkdir(parents=True, exist_ok=True)
        return True
    except Exception as e:
        return False


def flatten_directory(directory, destination, logger=None):
    destination = pathlib.Path(destination)
    path = pathlib.Path(directory)
    for file in path.rglob("*"):
        if file.is_file():
            file_destination = destination / file.name
            lg.Logger.log(f"{file} -> {file_destination}", logger, lg.Logger.TieredTypes.DEBUG)
            lg.Logger.log(f"Copying: {file} to {file_destination}", logger, lg.Logger.TieredTypes.INFO)
            if not copy_file(file, file_destination, logger):
                lg.Logger.log(f"Error copying {file} to {file_destination}", logger, lg.Logger.TieredTypes.ERROR)


def get_sizes_of_targets_as_list(targets, logger=None):
    results = []
    for target in targets:
        try:
            results.append(get_target_size(target))
        except Exception as e:
            lg.Logger.log(f"Could not get size for {target}")
            results.append(-1)
    return results


def concat_path_comps_as_path(string1, string2):
    return pathlib.Path(string1, string2)


def concat_path_comps_as_string(string1, string2):
    return str(concat_path_comps_as_path(string1, string2))