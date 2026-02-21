Project Name: DupPictures
Objective: The Objective of this project is to create a python program that compares pictures (image files) between a source folder and and destination folder and present them to the user and allow the user to select matching images. Those images which are not selected by the user can be optionally moved to the destination folder. 

Description:
1. Allow the uset to select the source and destination folders using tkinter 
2. Scan images files (with extentions jpg,tiff,heic,mov,mp4,png) in both folders and create a dictionary for each folder that is indexed by the image name and contains (attribute) values for:
    a) A boolean to indicate that the soruce file name is contained in the destination file name
    b) A unique (scikit-image) value of the image
    c) The date taken (if available)
    d) The file size
    e) The image resolution (horizontal & vertical)
3. Iterate over each image in the source folder and compare the image with each image in destination folder.
4. Create a dictionary where the key is the source image name, and the value is the destination image name if there is a match, else the value is blank
5. Using tkinter, create a display showing each source image followed by a check box and the destination image (if there is a matching destination file otherwise blank).  Distribute the 3 items across the page width and add labels at the top of each page. Do not display the source image if there is not an associated value in the dictionary. Show the attributes of each image below the source and destination images.
6. Add Move and Cancel buttons at the bottom of the display. If the user selectes the Move button, move source images to the destination folder if the check box was selected by the user. Cancel button, if selected, will end the program without moving any of the images