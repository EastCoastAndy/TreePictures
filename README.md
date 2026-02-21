Project Name: TreePictures

Objective: The Objective of this project is to create a listing of the directories (folders) under a user selected folder. It is expected to be useful in creating a tree listing where the name of the sub-folder containg images is listed in a hierachial fashion

Description:  The TreePictures python program will list each directory or section recursively along with the number of image files in that directory/section.  A section is defined by either the name of a non empty subdirectory, or a prefix that is included in the name of each image file.  Image files have extensions of either jpg, tiff, heic, mov, mp4, png, mov, mp4

Details:
1. Allow the user to select the source folder using tkinter.  This is known as the Top Level Directory (TLD) and it is at Level 0.
2. Recursively scan directories under the TLD. Each subdirectory below the current folder is 1 level below the TLD.
3. For each subfolder encountered, parse the filename of each image file.  If the file name does not include a hyphen ('-') then count the number of those files. And list the number of those files next to the subfolder.  Otherwise count the number of image files with the same prefix name (section name).
4. Once all image files are processed print out the subdirectory or section name preceeded by 4 spaces for each directory level below the TLD.


