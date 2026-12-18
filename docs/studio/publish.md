---
title: Publish a lesson
heading: Share the video lesson
label: 03 / PUBLISH
film: publish
summary: Export the video and captions, test the student view and publish the folder.
alt: Studio exports a static website with video and captions, followed by playback and practice in the learner view.
---

## Export the website

1. With editing enabled, select **Share → Static website**.
2. Choose **Video and captions**, then **Prepare website → Download website**.
3. Extract **site.zip** to an empty folder. Keep **index.html** and the **media** folder together.

[Try the finished student lesson](demo/index.html). Play the video, seek to the final scene and select **11 m**. The recording shows the export and student check. Practice responses are ungraded.

## Make the link public

Only publish material cleared for sharing. Review the text and the hosting plan first.

1. Sign in to your Netlify team and open [Netlify Drop](https://app.netlify.com/drop).
2. Drag in the extracted folder containing **index.html**. Leave the source project and any private files on your computer.
3. Wait for deployment. Open the resulting HTTPS address in a private window. Check video playback and captions again before sharing the link.

A 404 usually means you selected the parent folder. A missing video can mean the **media** folder was left out. For later updates use **Deploys** in the same project.

[Netlify deployment help](https://docs.netlify.com/manage/projects/add-new-project/)
