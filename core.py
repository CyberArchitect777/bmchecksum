"""
BMChecksum: A file hashing program to store and later verify the checksums of files
Copyright (C) 2025 Barrie Millar

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

import errno
import hashlib
import os
import stat
import traceback
from datetime import datetime

def use_extended_length_path(path):

    """
    Prefix a path with the Win32 extended-length syntax (\\\\?\\) so that file operations
    are not limited to MAX_PATH (260 characters). Has no effect on non-Windows platforms.
    :param path: The path to convert
    :return: The extended-length path on Windows, or the original path elsewhere
    """

    if os.name != "nt":
        return path
    path = os.path.abspath(path)
    if path.startswith("\\\\?\\"):
        return path
    if path.startswith("\\\\"):
        # UNC path, e.g. \\server\share\... becomes \\?\UNC\server\share\...
        return "\\\\?\\UNC\\" + path[2:]
    return "\\\\?\\" + path

def start_upgrade_process(base_directory, message_destination=print):

    """
    Upgrade version 1.0 checksums to version 1.1 if the older checksums are detected.
    :param base_directory: The base directory to walk through
    :param message_destination: The function to call to output the message
    :return: True if the operation completed, False if an unknown error stopped it, a
    directory of checksums could not be read or a checksum file could not be upgraded
    """

    # Ensure that any unknown errors are displayed to the user as part of the program execution
    try:
        # Use an extended-length path so that long paths are handled correctly on Windows
        base_directory = use_extended_length_path(base_directory)

        # Check for version 1.0 checksum directories, named bm-md5sums and bm-sha1sums in the base directory

        older_version_found = False
        # Check for the existence of any older versions of checksum data
        if os.path.exists(os.path.join(base_directory, "bm-md5sums")) or os.path.exists(os.path.join(base_directory, "bm-sha1sums")):
            older_version_found = True
        if older_version_found == True:
            start_date = datetime.now()
            files_processed = 0
            unreadable_directories = []
            # Checksum files that could not be given their new extension
            files_not_upgraded = 0
            # Check for existing MD5 current version checksum directories
            if os.path.exists(os.path.join(base_directory, "bm11-md5sums")):
                output_message("Current version of MD5 checksum data found. Skipping MD5 checksum upgrade...\n", message_destination)
            elif os.path.exists(os.path.join(base_directory, "bm-md5sums")):
                output_message("Upgrading legacy MD5 checksums to current format...\n", message_destination)
                # Rename the bm-md5sums directory to bm11-md5sums
                os.rename(os.path.join(base_directory, "bm-md5sums"), os.path.join(base_directory, "bm11-md5sums"))
                file_paths = create_file_list(os.path.join(base_directory, "bm11-md5sums"), unreadable_directories, exclude_checksum_folders=False)
                # Rename the files in the new bm11-md5sums directory to have an .md5 extension
                renamed, not_renamed = add_extension_to_checksum_files(file_paths, ".md5", base_directory, message_destination)
                files_processed += renamed
                files_not_upgraded += not_renamed
            # Check for existing SHA-1 current version checksum directories
            if os.path.exists(os.path.join(base_directory, "bm11-sha1sums")):
                output_message("Current version of SHA-1 checksum data found. Skipping SHA-1 checksum upgrade...\n", message_destination)
            elif os.path.exists(os.path.join(base_directory, "bm-sha1sums")):
                output_message("Upgrading legacy SHA-1 checksums to current format...\n", message_destination)
                os.rename(os.path.join(base_directory, "bm-sha1sums"), os.path.join(base_directory, "bm11-sha1sums"))
                file_paths = create_file_list(os.path.join(base_directory, "bm11-sha1sums"), unreadable_directories, exclude_checksum_folders=False)
                renamed, not_renamed = add_extension_to_checksum_files(file_paths, ".sha1", base_directory, message_destination)
                files_processed += renamed
                files_not_upgraded += not_renamed
            end_date = datetime.now()
            time_elapsed = end_date - start_date
            output_message("Checksum upgrade complete. " + str(files_processed) + " checksum files(s) upgraded. The operation took " + return_human_readable_time_elapsed(time_elapsed) + "\n", message_destination)
            # Checksum files inside a directory that could not be read have not been upgraded
            if len(unreadable_directories) > 0:
                report_unreadable_directories(unreadable_directories, base_directory, message_destination)
                output_message("\nThe checksum files inside the directories listed above have not been upgraded and need upgrading by hand.\n", message_destination)
            if files_not_upgraded > 0:
                output_message(str(files_not_upgraded) + " checksum file(s) listed above could not be upgraded and have been left as they were. They need upgrading by hand.\n", message_destination)
            if len(unreadable_directories) > 0 or files_not_upgraded > 0:
                return False
        else:
            output_message("No legacy BMChecksum files found.", message_destination)
        return True
    except Exception as error:
        documentUnknownError(error, message_destination)
        return False

def add_extension_to_checksum_files(file_paths, extension, base_directory, message_destination=print):

    """
    Add the checksum version 1.1 extension to every version 1.0 checksum file listed, without ever
    replacing an existing file. In version 1.0 a checksum file has the same name as the file it
    belongs to, so original files named, for example, "photo" and "photo.md5" have checksum files
    with those same names. The longest names are therefore renamed first, so that "photo.md5"
    has become "photo.md5.md5" before "photo" takes the name "photo.md5". Should a new name still
    be taken by anything at all, the checksum file is reported and left as it is.
    :param file_paths: The checksum files to rename
    :param extension: The extension to add, ".md5" or ".sha1"
    :param base_directory: The base directory the reported paths are shown relative to
    :param message_destination: The function to call to output the message
    :return: A tuple of the number of files renamed and the number that could not be renamed
    """

    renamed = 0
    not_renamed = 0
    # Longest first, as a name with the extension added is always longer than the name without it
    for file_path in sorted(file_paths, key=len, reverse=True):
        new_file_path = file_path + extension
        if os.path.lexists(new_file_path):
            output_message("* Unable to upgrade checksum file, as its new name is already in use: " + return_display_path(file_path, base_directory), message_destination)
            not_renamed += 1
            continue
        try:
            os.rename(file_path, new_file_path)
            renamed += 1
        except OSError as error:
            output_message("* Unable to upgrade checksum file: " + return_display_path(file_path, base_directory) + " (" + describe_os_error(error) + ")", message_destination)
            not_renamed += 1
    return renamed, not_renamed

def return_quick_guide():

    """
    Return a quick guide to every operation, for display in the graphical editions. It is kept
    here so that every edition describes the operations in exactly the same way.
    :return: The quick guide as a list of lines
    """

    return [
        "BMChecksum quick guide",
        "",
        "Choose a directory, then press the button for the operation you want.",
        "",
        "Calculate All Checksums",
        "  Creates MD5 and SHA-1 checksums for every file in the directory and all of its",
        "  subdirectories, stored in the bm11-md5sums and bm11-sha1sums folders inside it.",
        "  Existing checksums are never replaced, so running it again only adds checksums",
        "  for files that do not have them yet.",
        "",
        "Calculate MD5 Checksums / Calculate SHA-1 Checksums",
        "  The same as above, but creating only one type of checksum.",
        "",
        "Verify Checksums",
        "  Checks every file against the checksums stored in the chosen directory. It reports",
        "  files that have changed, files without checksums and checksums for missing files.",
        "",
        "Verify Checksums In All Direct Subfolders",
        "  Runs Verify Checksums on each folder directly inside the chosen directory in turn.",
        "",
        "Seek And Verify All Checksums",
        "  Searches the chosen directory and every folder below it for checksum data and",
        "  verifies every set found, including sets that sit inside other sets.",
        "",
        "Seek And Verify Top Level Checksums",
        "  As above, but once a set of checksum data is found, the folders below it are not",
        "  searched, so only the outermost sets are verified. Files inside a nested set are",
        "  still verified against the outer set's checksums.",
        "",
        "Upgrade Legacy Checksums",
        "  Converts checksum version 1.0 data (bm-md5sums and bm-sha1sums) in the chosen",
        "  directory to the current version 1.1, without recalculating any checksums.",
        "",
        "Lines starting with * report a problem that needs attention. Lines starting with Note:",
        "are for information only. Links to directories are not followed, and are noted.",
    ]

def documentUnknownError(exception_error, message_destination=print):
        
        """
        Document an unknown exception error that occurred during the program execution.
        :param error: The error message to display to the user
        :param message_destination: The function to call to output the message
        """
        
        output_message("An unknown error occurred during this operation\n", message_destination)
        output_message("The exception error is shown below\n", message_destination)
        # Provide the error and traceback
        output_message(str(exception_error) + "\n", message_destination)
        output_message("Traceback:\n" + traceback.format_exc(), message_destination)

def verify_all_checksums_in_all_direct_subdirectories(base_directory, message_destination=print):
    
    """
    Verifies all checksums found in all direct subdirectories in sequence
    :param base_directory: The base directory to walk through
    :param message_destination: The function to call to output the message
    :return: True if every direct subdirectory was verified without a single problem being
    found, otherwise False (including subdirectories holding no verification data, or there
    being no subdirectories at all)
    """

    try:
        # Use an extended-length path so that long paths are handled correctly on Windows
        base_directory = use_extended_length_path(base_directory)

        # Store current date and time for later use
        start_date = datetime.now()
        # Read list of file and folders in base_directory
        entries_list = os.listdir(base_directory)
        dir_list = []
        for entries in entries_list:
            # If entries is a directory, add it to the list
            if os.path.isdir(os.path.join(base_directory, entries)):
                dir_list.append(entries)
        # Nothing would be verified without any subdirectories, so this must not look like a success
        if len(dir_list) == 0:
            output_message("No direct subdirectories could be found to verify. Aborting...\n", message_destination)
            return False
        # For each directory in the list, verify the checksums
        all_verified = True
        for directory in dir_list:
            output_message("Verifying files in directory: " + directory + "\n", message_destination)
            if start_verification_process(os.path.join(base_directory, directory), True, message_destination) != True:
                all_verified = False
        end_date = datetime.now()
        time_elapsed = end_date - start_date
        output_message("Verification of all direct subdirectories complete. Operation took " + return_human_readable_time_elapsed(time_elapsed) + "\n", message_destination)
        return all_verified
    except Exception as error:
        documentUnknownError(error, message_destination)
        return False

def verify_top_level_checksums_in_all_subdirectories(base_directory, message_destination=print):

    """
    Seeks out only the top level directories holding checksum data underneath and including the
    base directory, and verifies each one in turn. Once a directory holding checksum data is
    found, the directories below it are not searched, so checksum data nested inside another
    directory's checksum data is not verified separately. The files it covers are still verified
    as part of the outer directory's own checksums.
    :param base_directory: The base directory to walk through
    :param message_destination: The function to call to output the message
    :return: As for verify_all_checksums_in_all_subdirectories
    """

    return verify_all_checksums_in_all_subdirectories(base_directory, message_destination, True)

def verify_all_checksums_in_all_subdirectories(base_directory, message_destination=print, top_level_only=False):

    """
    Seeks out every directory holding checksum data underneath and including the base directory
    and verifies each one in turn. Directories holding legacy (checksum version 1.0) data are
    announced as needing an upgrade and are not verified.
    :param base_directory: The base directory to walk through
    :param message_destination: The function to call to output the message
    :param top_level_only: If True, directories below a directory holding checksum data are not
    searched, so that only the top level directories holding checksum data are verified
    :return: True if checksum data was found and every directory holding it was verified without
    a single problem being found, otherwise False (including when legacy data was found, as
    those checksums have not been verified)
    """

    # The wording of the messages reflects which directories are being sought out
    directory_description = "top level directories" if top_level_only == True else "directories"

    try:
        # Use an extended-length path so that long paths are handled correctly on Windows
        base_directory = use_extended_length_path(base_directory)

        # Store current date and time for later use
        start_date = datetime.now()
        output_message("Seeking out all " + directory_description + " holding checksum data...\n", message_destination)
        unreadable_directories = []
        linked_directories = []
        checksum_directories = find_checksum_directories(base_directory, unreadable_directories, top_level_only, linked_directories)
        # Links inside a directory that is about to be verified are reported by its own verification
        current_directories = [directory for directory, current_data_found, _ in checksum_directories if current_data_found == True]
        linked_directories = [directory for directory in linked_directories if not is_inside_any_directory(directory, current_directories)]
        if len(checksum_directories) == 0:
            report_linked_directories(linked_directories, base_directory, message_destination)
            report_unreadable_directories(unreadable_directories, base_directory, message_destination)
            output_message("No verification data could be found in any directory. Aborting...\n", message_destination)
            return False
        else:
            directories_verified = 0
            all_verified = True
            legacy_directories = []
            for directory, current_data_found, legacy_data_found in checksum_directories:
                display_path = return_display_path(directory, base_directory)
                # Legacy checksums cannot be verified as they are held in a format this version no longer reads
                if legacy_data_found == True:
                    legacy_directories.append(display_path)
                    output_message("* Legacy checksum data found in directory: " + display_path, message_destination)
                    output_message("  These checksums need upgrading to the current standard and have not been verified.\n", message_destination)
                if current_data_found == True:
                    output_message("Verifying files in directory: " + display_path + "\n", message_destination)
                    if start_verification_process(directory, True, message_destination) != True:
                        all_verified = False
                    directories_verified += 1
            if len(linked_directories) > 0:
                report_linked_directories(linked_directories, base_directory, message_destination)
                output_message("", message_destination)
            # Directories that could not be searched may hold checksum data that has not been verified
            if len(unreadable_directories) > 0:
                all_verified = False
                report_unreadable_directories(unreadable_directories, base_directory, message_destination)
                output_message("  These directories could not be searched for checksum data, so anything inside them has not been verified.\n", message_destination)
            # Remind the user of every directory still holding legacy data so that none are overlooked
            if len(legacy_directories) > 0:
                all_verified = False
                output_message("Legacy checksum data was found in " + str(len(legacy_directories)) + " directory(s):", message_destination)
                for legacy_directory in legacy_directories:
                    output_message("* " + legacy_directory, message_destination)
                output_message("\nPlease use the upgrade option on each of these directories to bring them up to the current standard (checksum version 1.1).\n", message_destination)
            end_date = datetime.now()
            time_elapsed = end_date - start_date
            output_message("Verification of all " + directory_description + " holding checksum data complete. " + str(directories_verified) + " directory(s) verified. Operation took " + return_human_readable_time_elapsed(time_elapsed) + "\n", message_destination)
            return all_verified
    except Exception as error:
        documentUnknownError(error, message_destination)
        return False

def find_checksum_directories(base_directory, unreadable_directories=None, top_level_only=False, linked_directories=None):

    """
    Walk the base directory, including the base directory itself, and find every directory
    holding at least one checksum folder of either the current or the legacy standard.
    :param base_directory: The base directory to walk through
    :param unreadable_directories: An optional list that any directory which could not be read
    is added to, as an OSError, as checksum data inside it could not be looked for
    :param top_level_only: If True, the directories below a directory holding checksum data are
    not searched, so only the top level directories holding checksum data are found
    :param linked_directories: An optional list that the path of any link to a directory is added
    to, as links are not followed when searching
    :return: A list of tuples holding the directory path, whether current checksum data was
    found and whether legacy checksum data was found
    """

    checksum_directories = []
    for root, dirs, files in os.walk(base_directory, onerror=unreadable_directories.append if unreadable_directories is not None else None):
        # Do not descend into checksum folders as they hold checksum data rather than original files.
        # Sorting is also done here to ensure that directories are reported in a predictable order.
        dirs[:] = sorted(directory for directory in dirs if directory not in ("bm11-md5sums", "bm11-sha1sums", "bm-md5sums", "bm-sha1sums"))
        current_data_found = os.path.exists(os.path.join(root, "bm11-md5sums")) or os.path.exists(os.path.join(root, "bm11-sha1sums"))
        legacy_data_found = os.path.exists(os.path.join(root, "bm-md5sums")) or os.path.exists(os.path.join(root, "bm-sha1sums"))
        if current_data_found == True or legacy_data_found == True:
            checksum_directories.append((root, current_data_found, legacy_data_found))
            # When only top level checksum data is wanted, search no further below this directory
            if top_level_only == True:
                dirs[:] = []
        if linked_directories is not None:
            linked_directories.extend(find_links(root, dirs))
    return checksum_directories

def return_display_path(directory, base_directory):

    """
    Return a path suitable for display to the user, shown relative to the base directory.
    :param directory: The directory to display
    :param base_directory: The base directory the display path is relative to
    :return: The relative path, or a description of the base directory if they are the same
    """

    display_path = os.path.relpath(directory, base_directory)
    if display_path == ".":
        return "<base directory>"
    return display_path

def start_verification_process(absolute_path, omit_statistics, message_destination=print):

    """
    Start the verification process on the base directory.
    :param absolute_path: The absolute base path to walk through
    :param omit_statistics: Whether to omit the statistics at the end of the verification process
    :param message_destination: The function to call to output the message
    :return: True if verification data was found and no problems at all were found, otherwise
    False (including when no verification data could be found)
    """

    try:
        # Use an extended-length path so that long paths are handled correctly on Windows
        absolute_path = use_extended_length_path(absolute_path)

        md5_present = 0
        sha1_present = 0

        # Check to see if the "bm11-md5sums" and "bm11-sha1sums" directories exist
        if os.path.exists(os.path.join(absolute_path, "bm11-md5sums")):
            md5_present = 1
        if os.path.exists(os.path.join(absolute_path, "bm11-sha1sums")):
            sha1_present = 1
        # If neither checksum folder is present, abort the verification process        
        if md5_present == 0 and sha1_present == 0:
            output_message("No verification data could be found. Aborting...\n", message_destination)
            return False
        else:
            # Store current date and time for later use if omit_statistics is False
            if omit_statistics == False:
                start_date = datetime.now()
            output_message("Verifying based on files and checksums available...\n", message_destination)
            unreadable_directories = []
            linked_directories = []
            file_paths = create_file_list(absolute_path, unreadable_directories, linked_directories)
            error_flag = False
            # Create processed list to hold a count of actual, md5 and sha1 files as well as a count of all errors
            processed = [0, 0, 0, 0]
            for file_path in file_paths:
                processed[0] += 1
                # Calculate the checksums of the current file based on the checksum directories available.
                # Both checksums are calculated from a single read of the file where both are needed.
                algorithms = []
                if md5_present == 1:
                    algorithms.append("md5")
                if sha1_present == 1:
                    algorithms.append("sha1")
                # Calculate the relative paths of the files
                relative_path = os.path.relpath(file_path, absolute_path)
                # A file that cannot be read is reported as an error and verification continues with
                # the next file. Missing checksums are still reported for it below.
                try:
                    file_checksums = calculate_checksums(file_path, algorithms)
                except OSError as error:
                    file_checksums = None
                    output_message("* Unable to read file, so it could not be verified: " + relative_path + " (" + describe_os_error(error) + ")", message_destination)
                    processed[3] += 1
                    error_flag = True
                if md5_present == 1:
                    # Check to see if the md5 checksum file exists and report it if not.
                    if not os.path.exists(os.path.join(absolute_path, "bm11-md5sums", relative_path + ".md5")):
                        output_message("* MD5 checksum is missing for file: " + os.path.relpath(file_path, absolute_path), message_destination)
                        processed[3] += 1
                        error_flag = True
                    else:
                        # Add one to the count of md5 files found
                        processed[1] += 1
                        # Read the MD5 checksum from the file and check if the stored checksum matches the one from the actual file
                        if file_checksums is not None:
                            try:
                                checksum_md5 = read_stored_checksum(os.path.join(absolute_path, "bm11-md5sums", relative_path + ".md5"))
                            except (OSError, UnicodeDecodeError) as error:
                                checksum_md5 = None
                                output_message("* Unable to read MD5 checksum file, so the file could not be verified: " + relative_path + " (" + describe_os_error(error) + ")", message_destination)
                                processed[3] += 1
                                error_flag = True
                            if checksum_md5 is not None and file_checksums["md5"] != checksum_md5:
                                output_message("* File does not match MD5 checksum: " + os.path.relpath(file_path, absolute_path), message_destination)
                                processed[3] += 1
                                error_flag = True
                if sha1_present == 1:
                    # Check to see if the sha1 checksum file exists and report it if not.
                    if not os.path.exists(os.path.join(absolute_path, "bm11-sha1sums", relative_path + ".sha1")):
                        output_message("* SHA-1 checksum is missing for file: " + os.path.relpath(file_path, absolute_path), message_destination)
                        processed[3] += 1
                        error_flag = True
                    else:
                        # Add one to the count of sha1 files found
                        processed[2] += 1
                        # Read the SHA1 checksum from the file and check if the stored checksum matches the one from the actual file
                        if file_checksums is not None:
                            try:
                                checksum_sha1 = read_stored_checksum(os.path.join(absolute_path, "bm11-sha1sums", relative_path + ".sha1"))
                            except (OSError, UnicodeDecodeError) as error:
                                checksum_sha1 = None
                                output_message("* Unable to read SHA-1 checksum file, so the file could not be verified: " + relative_path + " (" + describe_os_error(error) + ")", message_destination)
                                processed[3] += 1
                                error_flag = True
                            if checksum_sha1 is not None and file_checksums["sha1"] != checksum_sha1:
                                output_message("* File does not match SHA-1 checksum: " + os.path.relpath(file_path, absolute_path), message_destination)
                                processed[3] += 1
                                error_flag = True
            # Account for every file held in the checksum folders
            record_errors = 0
            if md5_present == 1:
                record_errors += check_checksum_records(absolute_path, "bm11-md5sums", ".md5", "MD5", linked_directories, unreadable_directories, message_destination)
            if sha1_present == 1:
                record_errors += check_checksum_records(absolute_path, "bm11-sha1sums", ".sha1", "SHA-1", linked_directories, unreadable_directories, message_destination)
            if record_errors > 0:
                processed[3] += record_errors
                error_flag = True
            report_linked_directories(linked_directories, absolute_path, message_destination)
            # Report any directory, of files or of checksums, that could not be read, as nothing in it was verified
            if len(unreadable_directories) > 0:
                processed[3] += report_unreadable_directories(unreadable_directories, absolute_path, message_destination)
                error_flag = True
            if omit_statistics == False:
                end_date = datetime.now()
                time_elapsed = end_date - start_date
                if error_flag == True:
                    output_message("\nVerification complete. Operation took " + return_human_readable_time_elapsed(time_elapsed) + "\n", message_destination)
                else:
                    output_message("Verification complete. Operation took " + return_human_readable_time_elapsed(time_elapsed) + "\n", message_destination)
                output_message("Files processed: " + str(processed[0]), message_destination)
                output_message("MD5 checksums processed: " + str(processed[1]), message_destination)
                output_message("SHA-1 checksums processed: " + str(processed[2]), message_destination)
                output_message("Errors found: " + str(processed[3]) + "\n", message_destination)
            elif omit_statistics == True and error_flag == True:
                # Insert a new line to make the display better
                output_message("", message_destination)
            # Every problem found adds to the error count, so a count of zero means a clean verification
            return processed[3] == 0
    except Exception as error:
        documentUnknownError(error, message_destination)
        return False

def return_human_readable_time_elapsed(time_elapsed):
    
    """
    Convert an elapsed time into a human-readable string of hours, minutes and seconds.
    Hours are not capped at 24, so operations lasting a day or more are shown in hours.
    :param time_elapsed: The time elapsed as a datetime.timedelta
    :return: A human-readable string of the time elapsed
    """

    # Round the whole elapsed time to the nearest second before splitting it up, so that no
    # part can ever be rounded up to 60
    total_seconds = round(time_elapsed.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    # Only show the hours and minutes if they are more than zero
    if hours > 0:
        return str(hours) + " hours, " + str(minutes) + " minutes and " + str(seconds) + " seconds."
    elif minutes > 0:
        return str(minutes) + " minutes and " + str(seconds) + " seconds."
    else:
        return str(seconds) + " seconds."

def start_checksum_process(absolute_path, mode, message_destination=print):
    
    """
    Start the checksumming process on the base directory.
    :param absolute_path: The absolute base path to walk through
    :param mode: The mode to run the checksumming process
    0 = Both MD5 and SHA-1
    1 = MD5 only
    2 = SHA-1 only
    :param message_destination: The function to call to output the message
    :return: True if the operation completed with every file read, False if an unknown error
    stopped it, any file or directory could not be read or any checksum could not be created
    """

    try:
        # Use an extended-length path so that long paths are handled correctly on Windows
        absolute_path = use_extended_length_path(absolute_path)

        addition = False
        # Create the directories "bm11-md5sums" and "bm11-sha1sums" if they don't exist
        if not os.path.exists(os.path.join(absolute_path, "bm11-md5sums")) and (mode == 0 or mode == 1):
            os.makedirs(os.path.join(absolute_path, "bm11-md5sums"))
            output_message("MD5 checksum folder not found in starting directory. Creating new checksums for all discovered files...", message_destination)
        elif mode == 0 or mode == 1:
            output_message("MD5 checksum folder found in starting directory. Adding checksums for new files only...", message_destination)
            addition = True
        if not os.path.exists(os.path.join(absolute_path, "bm11-sha1sums")) and (mode == 0 or mode == 2):
            os.makedirs(os.path.join(absolute_path, "bm11-sha1sums"))
            output_message("SHA-1 checksum folder not found in starting directory. Creating new checksums for all discovered files...", message_destination)
        elif mode == 0 or mode == 2:
            output_message("SHA-1 checksum folder found in starting directory. Adding checksums for new files only...", message_destination)
            addition = True
        if addition == True:
            output_message("Existing checksum will not be replaced.", message_destination)
        unreadable_directories = []
        linked_directories = []
        file_paths = create_file_list(absolute_path, unreadable_directories, linked_directories)
        # Store current date and time for later use
        start_date = datetime.now()
        output_message("\nCalculating new checksums...", message_destination)
        files_processed = 0
        unreadable_files = 0
        # Checksum files that could not be created because their names would be too long
        names_too_long = 0
        for file_path in file_paths:
            # Calculate the relative paths of the files and directories
            relative_path = os.path.relpath(file_path, absolute_path)
            relative_dir_path = os.path.relpath(os.path.dirname(file_path), absolute_path)
            md5_file_path = os.path.join(absolute_path, "bm11-md5sums", relative_path + ".md5")
            sha1_file_path = os.path.join(absolute_path, "bm11-sha1sums", relative_path + ".sha1")
            # Work out which checksums this file still needs. Existing checksums are never replaced,
            # so a file that already has every checksum the mode requires does not need to be read.
            algorithms = []
            if (mode == 0 or mode == 1) and not os.path.exists(md5_file_path):
                algorithms.append("md5")
            if (mode == 0 or mode == 2) and not os.path.exists(sha1_file_path):
                algorithms.append("sha1")
            if len(algorithms) == 0:
                continue
            # Calculate the checksums needed. Both checksums are calculated from a single read of the
            # file where both are needed. A file that cannot be read is reported and skipped without
            # any checksum being written for it, so that it is picked up by a later run.
            try:
                file_checksums = calculate_checksums(file_path, algorithms)
            except OSError as error:
                output_message("* Unable to read file, so no checksums have been created for it: " + relative_path + " (" + describe_os_error(error) + ")", message_destination)
                unreadable_files += 1
                continue
            # Avoid joining a "." segment, which extended-length paths cannot normalize away
            md5_dir_path = os.path.join(absolute_path, "bm11-md5sums", relative_dir_path) if relative_dir_path != "." else os.path.join(absolute_path, "bm11-md5sums")
            sha1_dir_path = os.path.join(absolute_path, "bm11-sha1sums", relative_dir_path) if relative_dir_path != "." else os.path.join(absolute_path, "bm11-sha1sums")
            # Write the output of the checksum functions to a mirrored directory structure to the
            # original files underneath the bm11-md5sums and bm11-sha1sums directories, creating a
            # new directory for the new checksums if it doesn't exist
            checksums_to_write = []
            if "md5" in file_checksums:
                checksums_to_write.append(("MD5", md5_dir_path, md5_file_path, file_checksums["md5"]))
            if "sha1" in file_checksums:
                checksums_to_write.append(("SHA-1", sha1_dir_path, sha1_file_path, file_checksums["sha1"]))
            checksum_written = False
            for algorithm_name, checksum_dir_path, checksum_file_path, checksum in checksums_to_write:
                try:
                    if not os.path.exists(checksum_dir_path):
                        os.makedirs(checksum_dir_path)
                    write_checksum_file(checksum_file_path, checksum)
                    checksum_written = True
                except OSError as error:
                    # A name that is too long only affects this one file, so the rest can carry on.
                    # Any other failure, such as a full disk, still stops the operation.
                    if is_name_too_long(error, checksum_file_path) == False:
                        raise
                    output_message("* Unable to create " + algorithm_name + " checksum, as the name of its checksum file would be too long: " + relative_path, message_destination)
                    names_too_long += 1
            if checksum_written == True:
                files_processed += 1
        unreadable_directory_count = report_unreadable_directories(unreadable_directories, absolute_path, message_destination)
        report_linked_directories(linked_directories, absolute_path, message_destination)
        end_date = datetime.now()
        time_elapsed = end_date - start_date
        output_message("\nChecksum calculation complete. " + str(files_processed) + " files(s) checksummed. Operation took " + return_human_readable_time_elapsed(time_elapsed) + "\n", message_destination)
        if unreadable_files > 0 or unreadable_directory_count > 0:
            output_message("Unreadable files: " + str(unreadable_files) + ". Unreadable directories: " + str(unreadable_directory_count) + ".", message_destination)
            output_message("Checksums have not been created for anything listed above. Once it can be read, run the calculation again to add them.\n", message_destination)
        if names_too_long > 0:
            output_message("Checksums not created because of long names: " + str(names_too_long) + ". Shorten the names of the files listed above, then run the calculation again to add them.\n", message_destination)
        return unreadable_files == 0 and unreadable_directory_count == 0 and names_too_long == 0
    except Exception as error:
        documentUnknownError(error, message_destination)
        return False

def create_file_list(absolute_path, unreadable_directories=None, linked_directories=None, exclude_checksum_folders=True):

    """
    Create a list of all files in the base directory and all sub-folders
    that are not in the immediate bm11-md5sums and bm11-sha1sums directories.

    :param absolute_path: The absolute base path to walk through
    :param unreadable_directories: An optional list that any directory which could not be read
    is added to, as an OSError. Without it, unreadable directories would be skipped silently.
    :param linked_directories: An optional list that the path of any link to a directory is added
    to, as links to directories are not followed
    :param exclude_checksum_folders: Whether to leave out the base directory's own checksum
    folders. False is for listing a checksum folder itself, where nothing may be overlooked.
    :return: List of file paths
    """

    def record_unreadable_directory(error):
        if unreadable_directories is not None:
            unreadable_directories.append(error)

    file_paths = []
    for root, dirs, files in os.walk(absolute_path, onerror=record_unreadable_directory):
        # Make sure that only the "bm11-md5sums" and "bm11-sha1sums" directories directly inside the
        # base directory are not traversed. Whole names are compared so that a directory such as
        # "bm11-md5sums-old" is still treated as an ordinary directory of files.
        if exclude_checksum_folders == True and root == absolute_path:
            dirs[:] = [directory for directory in dirs if directory not in ("bm11-md5sums", "bm11-sha1sums")]
        if linked_directories is not None:
            linked_directories.extend(find_links(root, dirs))
        for file in files:
            file_paths.append(os.path.join(root, file))
    return file_paths

def find_links(root, directories):

    """
    Find which of the directories listed by os.walk are links, and so will not be walked into.
    :param root: The directory holding the directories listed
    :param directories: The names of the directories
    :return: The paths of those that are links, in a predictable order
    """

    return [os.path.join(root, directory) for directory in sorted(directories) if os.path.islink(os.path.join(root, directory))]

def report_linked_directories(linked_directories, base_directory, message_destination=print):

    """
    Report every link to a directory that was skipped. Links may well be deliberate, so these are
    notes and not problems: they have no effect on the count of errors or on the final result.
    :param linked_directories: The paths of the links
    :param base_directory: The base directory the reported paths are shown relative to
    :param message_destination: The function to call to output the message
    """

    for directory in linked_directories:
        output_message("Note: Link to a directory skipped, so nothing inside it was processed: " + return_display_path(directory, base_directory), message_destination)

def is_inside_any_directory(path, directories):

    """
    Return whether a path is somewhere inside any of the directories given.
    :param path: The path to check
    :param directories: The directories, as paths built from the same base directory
    :return: True if the path is inside one of them, otherwise False
    """

    return any(path.startswith(os.path.join(directory, "")) for directory in directories)

def check_checksum_records(absolute_path, checksum_folder, extension, algorithm_name, linked_directories, unreadable_directories, message_destination=print):

    """
    Account for every file held in a checksum folder, reporting any that is not a checksum file
    and any whose original file is missing or was not verified.
    :param absolute_path: The base directory holding the checksum folder
    :param checksum_folder: The name of the checksum folder
    :param extension: The extension of its checksum files, ".md5" or ".sha1"
    :param algorithm_name: The name of the algorithm to display
    :param linked_directories: The links to directories that were skipped among the original files.
    Any found inside the checksum folder are added to it.
    :param unreadable_directories: A list that any directory which could not be read is added to
    :param message_destination: The function to call to output the message
    :return: The number of problems found
    """

    problems = 0
    checksum_folder_path = os.path.join(absolute_path, checksum_folder)
    linked_data_directories = list(linked_directories)
    for checksum_file_path in create_file_list(checksum_folder_path, unreadable_directories, linked_directories, False):
        checksum_name = os.path.basename(checksum_file_path)
        # Every checksum file is the name of its original file followed by the extension
        if not checksum_name.lower().endswith(extension) or len(checksum_name) == len(extension):
            output_message("* File in the " + algorithm_name + " checksum folder is not a checksum file: " + os.path.relpath(checksum_file_path, absolute_path), message_destination)
            problems += 1
            continue
        relative_path = os.path.relpath(checksum_file_path, checksum_folder_path)[:-len(extension)]
        original_file_path = os.path.join(absolute_path, relative_path)
        # An extension such as .MD5 is only the checksum file that verification read if the file
        # system ignores case. Otherwise it is a separate file whose contents were never checked.
        if not checksum_name.endswith(extension):
            used_checksum_path = os.path.join(checksum_folder_path, relative_path + extension)
            if not os.path.exists(used_checksum_path) or not os.path.samefile(checksum_file_path, used_checksum_path):
                output_message("* " + algorithm_name + " checksum file was not used, as its extension is not in lower case: " + os.path.relpath(checksum_file_path, absolute_path), message_destination)
                problems += 1
                continue
        # A directory that has taken the name of the original file does not stand in for it
        if not os.path.exists(original_file_path) or os.path.isdir(original_file_path):
            output_message("* " + algorithm_name + " checksum available for missing file: " + relative_path, message_destination)
            problems += 1
        # The base directory's own checksum folders are not verified as original files
        elif relative_path.split(os.sep)[0] in ("bm11-md5sums", "bm11-sha1sums"):
            output_message("* " + algorithm_name + " checksum available for a file inside a checksum folder, so it was not verified: " + relative_path, message_destination)
            problems += 1
        # Links to directories are not followed, so a file only reachable through one was not verified
        elif is_inside_any_directory(original_file_path, linked_data_directories):
            output_message("* " + algorithm_name + " checksum available for a file inside a link to a directory, so it was not verified: " + relative_path, message_destination)
            problems += 1
    return problems

def is_name_too_long(error, file_path):

    """
    Return whether an error creating a file was caused by its name or path being too long.
    :param error: The OSError raised
    :param file_path: The path of the file that could not be created
    :return: True if the name or path was too long, otherwise False
    """

    if error.errno == errno.ENAMETOOLONG:
        return True
    # Windows reports a name of more than 255 UTF-16 units only as an invalid name
    return os.name == "nt" and len(os.path.basename(file_path).encode("utf-16-le", "surrogatepass")) // 2 > 255

def check_regular_file(file_path):

    """
    Raise an OSError if a path is not an ordinary file. Opening a named pipe would otherwise wait
    forever for another program to write to it, and a device may never come to an end.
    :param file_path: The path to check, following any link
    """

    if not stat.S_ISREG(os.stat(file_path).st_mode):
        raise OSError(errno.EINVAL, "Not an ordinary file", file_path)

def describe_os_error(error):

    """
    Return a short description of an operating system error, such as "Permission denied",
    for display to the user alongside the path it relates to.
    :param error: The OSError raised
    :return: The description of the error
    """

    if isinstance(error, OSError) and error.strerror:
        return error.strerror
    return str(error)

def report_unreadable_directories(unreadable_directories, base_directory, message_destination=print):

    """
    Report every directory that could not be read while walking the base directory.
    :param unreadable_directories: The list of OSErrors recorded by create_file_list
    :param base_directory: The base directory the reported paths are shown relative to
    :param message_destination: The function to call to output the message
    :return: The number of directories reported
    """

    for error in unreadable_directories:
        output_message("* Unable to read directory, so its contents could not be processed: " + return_display_path(error.filename, base_directory) + " (" + describe_os_error(error) + ")", message_destination)
    return len(unreadable_directories)

def read_stored_checksum(checksum_file_path):

    """
    Read a stored checksum from a checksum file.
    :param checksum_file_path: The path to the checksum file
    :return: The checksum, after stripping any trailing newline for compatibility with the Bash
    version of the program
    """

    check_regular_file(checksum_file_path)
    with open(checksum_file_path, "r") as checksum_file:
        return (checksum_file.read()).rstrip()

def write_checksum_file(checksum_file_path, checksum):

    """
    Write a checksum to a new checksum file. If the write fails, the partly written file is
    removed so that it can never later be mistaken for a genuine checksum, and the error is
    raised again.
    :param checksum_file_path: The path of the checksum file to create
    :param checksum: The checksum to write
    """

    try:
        with open(checksum_file_path, "w") as checksum_file:
            checksum_file.write(checksum)
    except BaseException:
        try:
            if os.path.exists(checksum_file_path):
                os.remove(checksum_file_path)
        except OSError:
            pass
        raise

# The amount of data read from a file at a time when calculating checksums. The size of the
# chunks has no effect on the checksums produced, only on how quickly files are read.
CHECKSUM_READ_CHUNK_SIZE = 1024 * 1024

def calculate_checksums(file_path, algorithms):

    """
    Calculate the checksums of a file using one or more algorithms in a single read of the file,
    so that a file is only read once no matter how many checksums are required from it.

    :param file_path: Path to the file
    :param algorithms: List of hashing algorithms to use ("md5" and/or "sha1")
    :return: Dictionary mapping each requested algorithm to the checksum of the file
    """

    file_hashes = {}
    for algorithm in algorithms:
        if algorithm == "md5":
            file_hashes[algorithm] = hashlib.md5()
        elif algorithm == "sha1":
            file_hashes[algorithm] = hashlib.sha1()
        else:
            raise ValueError("Unsupported checksum algorithm: " + str(algorithm))

    check_regular_file(file_path)
    with open(file_path, "rb") as file:
        for file_chunk in iter(lambda: file.read(CHECKSUM_READ_CHUNK_SIZE), b""):
            for file_hash in file_hashes.values():
                file_hash.update(file_chunk)
    return {algorithm: file_hash.hexdigest() for algorithm, file_hash in file_hashes.items()}

def calculate_checksum(file_path, algorithm):

    """
    Calculate the checksum of a file using the specified algorithm.

    :param file_path: Path to the file
    :param algorithm: Hashing algorithm to use ("md5" or "sha1")
    :return: Checksum of the file
    """

    return calculate_checksums(file_path, [algorithm])[algorithm]

def output_message(message, output_destination=print):

    """
    Output a message to the console or to an alternative passed destination.
    :param message: The message to output
    :param message_destination: The function to call to output the message
    """

    # File names that are not valid text hold characters that cannot be displayed and would raise an
    # error, so show those characters as escape codes instead
    output_destination(message.encode("utf-8", "backslashreplace").decode("utf-8"))
