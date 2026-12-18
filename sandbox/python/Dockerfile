# Sandbox image for Python submissions.
# It contains Python and an unprivileged user. Nothing else.
FROM python:3.12-slim
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin sandbox
USER sandbox
WORKDIR /tmp
