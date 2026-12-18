# 08 · Run a local preview

[All chapters](index.md)

![Terminal replay of extracting site.zip and serving the public folder on port 8000.](media/serve.gif)

Open a terminal in the folder containing `site.zip`. Use a new, empty destination so older or private files cannot enter the upload. These commands use Python 3. If necessary, replace `python` with `python3` on macOS or `py` on Windows.

```sh
python -m zipfile -e site.zip public
python -m http.server 8000 --bind 127.0.0.1 --directory public
```

Open [the local preview](http://127.0.0.1:8000/) on the same computer. Look for **Lessons** and **Robot position estimation**. If you see a directory listing, check that `public/index.html` exists. Press **Ctrl+C** in the terminal when finished.

**Check** that the folder contains only the intended learner files. The local address works only on your computer. For private practice, skip to [Test as a student](verify.md).

---

[← Export the student files](export.md) · [**Deploy to Netlify →**](deploy.md)
