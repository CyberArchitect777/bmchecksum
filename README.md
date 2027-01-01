# BMChecksum
## By Barrie Millar
### A file hashing program to store and later verify the checksums of files

### Version 0.4.1

## Introduction

BMChecksum is a program to hash files recursively using standard algorithms and then store those codes in relative directories. At a later date, the original files can then be verified against the calculated checksums to confirm the byte integrity of the processed files. The language chosen to produce the modern version of this project is Python and is cross-platform with Windows and Linux at a minimum.

This new edition is based on a legacy software product I created long ago but never released. The original application was written as a Java GUI program and has been used for a number of years. A separate Bash script was also created to achieve the same purpose from the command-line. The codebases of both are currently outdated though and it is the purpose of this repository to create a modern version of this concept. Any versions produced here will be compatible with past checksum creations or offer a way to upgrade older hash codes to the newest standards. The latter will be achieved without requiring any checksum recalculations. 

The latest version of the original software application was compatible with checksum version 1.1, which used the MD5 and SHA1 hashing algorithms. It can be assumed that early official versions of this program will be compatible with this standard, despite the flaws that exist with these algorithms today.

## Running The Application

### Latest stable release

From version 0.4.0, each release is published on the releases page of this repository as a zip or tar.gz archive.

https://github.com/CyberArchitect777/bmchecksum/releases

Earlier versions were not packaged, but every version of the application can still be found under the tags section of this repository here:-

https://github.com/CyberArchitect777/bmchecksum/tags

To run version 0.4.1, the standard Python 3 interpreter must be installed and available. The BMChecksum compressed archive should then be extracted to a new directory. The following files should be run based on the application that the user wishes to run.

`python3 bmchecksum-cli.py` - To run the command-line version of the program (best done from a command-line interpreter). As the command-line version works via parameters, the instructions printed by this command will help the user proceed further.

`python3 bmchecksum-tkgui.py`- To run the Tkinter GUI version.

`python3 bmchecksum-kivygui.py` - To run the Kivy GUI version. An additional set of requirements must be installed to use this via `pip install -r requirements-kivygui.txt`.

Both GUI versions include a "Help" button that prints a quick guide to every operation.

### Latest source code

To acquire and run the latest source code, the following can be done. 

- If needed, download Git and install it.
- If needed, download the standard Python 3 interpreter and install it.
- Create a new directory and open a command-line terminal in this location. 
- Run the following to download this repository:-

    `git clone https://github.com/CyberArchitect777/bmchecksum.git`

- From the project directory, run the following as a starting point:

    `python3 bmchecksum-cli.py` 
    
    or 
    
    `python3 bmchecksum-tkgui.py`

    or

    `python3 bmchecksum-kivygui.py`

### Command-line usage

The command-line version is run as `python3 bmchecksum-cli.py <command> <base directory>`, using one of the following commands:-

- `-c` - Create all checksums for all subdirectories in the base directory
- `-cm` - Create only MD5 checksums for all subdirectories in the base directory
- `-cs` - Create only SHA-1 checksums for all subdirectories in the base directory
- `-v` - Verify file checksums in all subdirectories based on those found in the base directory
- `-s` - Verify file checksums in all direct subdirectories found in the base directory
- `-r` - Seek out and verify file checksums in every directory holding checksum data, starting at the base directory
- `-t` - Seek out and verify file checksums at only the highest level in each directory branch holding checksum data, starting at the base directory
- `-u` - Upgrade checksums from checksum version 1.0 to the latest version (1.1)
- `-h` - Help

When it finishes, the command-line version returns an exit status that scripts and scheduled tasks can check:-

- `0` - The operation completed successfully. When verifying, every file also matched the checksum.
- `1` - The command or base directory given was not valid.
- `2` - Problems were found while verifying, no verification data was found, or the operation could not complete. This includes any file or directory that could not be read.

## Repository

The GitHub repository is [here](https://github.com/CyberArchitect777/bmchecksum)

The main development branch is located in the root directory. All versions of this software are tagged and can also be acquired with Git. An example of how to do this with the v0.4.1 codebase is:-

`git checkout v0.4.1`

## Technical

### Program construction

This program was created using the following technologies:

- Python 3

### BM-Checksum Versions

0.4.1 - 1st of January, 2027

* Verification now reports a file as missing if a directory of the same name has taken its place. Previously this was not noticed.
* Verification now reports files in the checksum folders that are not checksum files.
* Verification now also reports checksum files that were not used, such as a photo.MD5 beside photo.md5 on systems where capital letters matter, or a checksum folder copied inside another checksum folder. Upgrading legacy checksums no longer overlooks files in such a folder.
* Links to directories have never been followed, but this was not mentioned. Each one skipped is now shown as a note, which does not count as an error. Checksums that exist for files inside such a link are reported as errors, as those files have not been verified.
* Verifying all direct subdirectories now reports a failure if there are none, instead of a success (exit status 2 on the command-line).
* Named pipes and other special files are now reported as unreadable instead of making the operation wait forever.
* A file whose name is too long to add .md5 or .sha1 to is now reported, and the remaining files are still checksummed. Previously the operation stopped.
* File names holding characters that cannot be displayed no longer stop an operation. Those characters are shown as escape codes.
* As verification is now stricter, checksum data that passed before may report problems that had gone unnoticed.

0.4.0 - 20th of December, 2026

* Added an option to all three editions to seek out and verify the checksums in only the top level directories holding checksum data. Once checksum data is found, the directories below it are not searched (`-t` on the command-line).
* Added a "Help" button to both GUI editions, which prints a quick guide to every operation.
* Files and directories that cannot be read are now reported, with the reason, and the operation carries on with everything else instead of stopping. Previously, directories that could not be read were skipped without any warning.
* The command-line edition now returns an exit status of 0 for success, 1 for an invalid command or directory and 2 when problems were found.
* Files are now read only once when both MD5 and SHA-1 checksums are needed, making operations faster. Larger chunking is also used to speed things up.
* Checksum calculation no longer reads files that already have all their checksums (new checksums were not written before in this scenario, so this was only a performance issue).
* The Tkinter GUI now stays responsive during long operations. In both GUI editions, the directory cannot be changed while an operation runs, and closing the window during an operation asks for confirmation first.
* Resolved an error at the end of operations lasting 24 hours or more, and elapsed times can no longer be shown as 60 seconds or 60 minutes.
* A partly written checksum file is now removed if writing it fails, so it cannot be mistaken for a genuine checksum later.
* Resolved an issue where upgrading legacy checksums could overwrite and lose a checksum when a directory held files whose names differed only by a .md5 or .sha1 ending.
* Folders whose names only begin with bm11-md5sums or bm11-sha1sums (such as bm11-md5sums-old) are now checksummed as ordinary folders. Existing checksum data will report their files as having missing checksums until the calculation is run again.
* The two GUI editions now use the same button names.

0.3.2 - 12th of September, 2026

* Added an option to all three editions to seek out and verify the checksums in every directory holding checksum data, starting at the chosen directory.

0.3.1 - 12th of September, 2026

* Resolved issues when handling long local and network path names in Windows.

0.3.0 - 10th of May, 2026

* Kivy GUI version completed. Like the Tkinter version, it is feature complete with the command-line version.

0.2.0 - 24th of April, 2025

* First Tkinter GUI version built. It is feature complete with the command-line version.

0.1.0 - 23rd of March, 2025

- Initial release of command-line edition.

### Checksum format versions

Version 1.1

Having checksum files with the same extension as the original files proved problematic and thus the extensions .md5 and .sha1 was added to each checksum file. To separate this version of the checksum system with the original, the checksum folders were renamed bm11-md5sums and bm11-sha1sums. An upgrade facility has been built into every bmchecksum tool to bring old checksums up to this version.

Version 1.0

In version 1.0, BMChecksum stored checksum files in the base directory being checksummed. If we assume this folder is called "home", then the directories bm-md5sums and bm-sha1sums were created inside this. A file clone of "home" is then created in the two checksum folders minus bm11-md5sums and bm11-sha1sums, although the content of the files created is only a md5 or sha1 checksum.

## Credits

- Github Copilot and later Claude Code for rapid development.
- ChatGPT for technical assistance and image generation.
- Black for code formatting.

## License

This project is licensed under the GNU General Public License v3.0 - see the [LICENSE](LICENSE) file for details.
