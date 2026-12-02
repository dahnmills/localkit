FROM ghcr.io/dwyschka/localkit-docker:latest

USER root
RUN docker-php-serversideup-s6-init

# ffmpeg is used to grab a single JPEG frame from a device's video stream
# for the cached camera thumbnails (see CameraThumbnailController).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY --chmod=755 ./entrypoint.d/ /etc/entrypoint.d/
COPY --chmod=644 ./certs/server.crt /etc/ssl/private/self-signed-web.crt
COPY --chmod=644 ./certs/server.key /etc/ssl/private/self-signed-web.key

COPY --chmod=755 s6/services/ /etc/s6-overlay/s6-rc.d/
COPY --chmod=755 s6/user/contents.d/ /etc/s6-overlay/s6-rc.d/user/contents.d/

# Recent s6-overlay versions rewrite the legacy user bundle's `type` files
# at container start (rc.init). The container runs as www-data, so those
# files must exist and be writable by it, or startup fails with
# "cannot create /etc/s6-overlay/s6-rc.d/user/type: Permission denied".
RUN mkdir -p /etc/s6-overlay/s6-rc.d/user/contents.d /etc/s6-overlay/s6-rc.d/user2/contents.d \
    && echo bundle > /etc/s6-overlay/s6-rc.d/user/type \
    && echo bundle > /etc/s6-overlay/s6-rc.d/user2/type \
    && chown -R www-data:www-data /etc/s6-overlay/s6-rc.d/user /etc/s6-overlay/s6-rc.d/user2

USER www-data

COPY --chown=www-data:www-data . /var/www/html
RUN mv /var/www/html/.env.example /var/www/html/.env
RUN chown www-data:www-data /var/www/html/storage/logs
RUN chown www-data:www-data /var/www/html/storage/app
RUN chown www-data:www-data /var/www/html/storage/database
RUN composer install
