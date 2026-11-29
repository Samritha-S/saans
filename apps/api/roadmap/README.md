# Saans API Roadmap Adapters

This directory holds non-active roadmap code kept outside `apps/api/app/` so no unreachable code remains in the main application paths:

- `sqlalchemy_profile_repository.py`: PostgreSQL + PostGIS + pgvector async `ProfileRepository` implementation (`SqlAlchemyProfileRepository`) matching the `ProfileRepository` protocol in `app/profile/repository.py`. The current prototype uses `InMemoryProfileRepository` by default.
