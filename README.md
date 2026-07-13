# EduStream

EduStream is a minimal admin-managed educational streaming platform for college interview preparation.

Only the admin can upload content. Students can browse subjects, watch uploaded videos, and download exam papers.

## Run

```powershell
C:\Users\meenu\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe app.py
```

Open:

- Student library: `http://127.0.0.1:8000`
- Admin dashboard: `http://127.0.0.1:8000/admin`

Default admin:

- Username: `admin`
- Password: `admin123`

## Storage

The app has two storage modes:

- Local fallback: files are saved under `uploads/videos` and `uploads/papers`.
- Cloudinary free-tier integration: set Cloudinary values in `.env`.

To enable Cloudinary:

1. Copy `.env.example` to `.env`.
2. Add `CLOUDINARY_CLOUD_NAME`.
3. Add `CLOUDINARY_UPLOAD_PRESET` from an unsigned upload preset.
4. Keep `STORAGE_MODE=auto`.

If Cloudinary is not configured, uploads still work locally.

## Interview Architecture

```text
Admin
  -> Login
  -> Upload subject videos and exam papers
  -> Backend validates and stores metadata
  -> Files go to Cloudinary or local fallback

Student
  -> Browse semester and subject
  -> Watch videos
  -> Download exam papers
```

## Core Concepts To Explain

- Authentication: verifying the admin.
- Authorization: only the admin can upload, edit, or delete.
- Database metadata: subject, video title, paper year, storage URL.
- File storage: large videos and PDFs are stored outside the database.
- Cloud storage fallback: Cloudinary free tier when configured, local storage during development.
