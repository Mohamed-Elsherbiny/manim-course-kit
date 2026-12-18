# 09 · Deploy to Netlify

[All chapters](index.md)

![Choose the public folder, check its layout and find the link to Netlify Drop.](media/deploy.gif)

The folder checker shown here runs in the MkDocs edition. On GitHub, follow the same checks manually. The recording ends before any upload.

Use this optional step when the material is cleared for public sharing. Check your account’s hosting limits and bandwidth charges first.

1. Open the extracted **public** folder and confirm that **index.html** is immediately inside it. Keep any **media** folder beside it.
2. Sign in to your intended Netlify team and open [Netlify Drop](https://app.netlify.com/drop).
3. Drag the **public** folder into the drop zone. Do not upload the Course Kit repository, the source project, secrets or student records.
4. Wait for deployment to finish. Open the HTTPS address Netlify provides and copy it for the next check.
5. For updates, use the **Deploys** area of the same project and upload a fresh export. Keep the previous working folder for recovery.

**Check** that the address opens the lesson list in a private window. If the root gives a 404, upload the folder directly containing `index.html`. If a video fails, check that you uploaded its media folder and preserved relative paths.

[Netlify’s manual deployment instructions](https://docs.netlify.com/manage/projects/add-new-project/)

---

[← Run a local preview](serve.md) · [**Test as a student →**](verify.md)
