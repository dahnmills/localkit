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
# Register our services in the s6-overlay user bundle via user-bundles.d.
# Recent s6-overlay ignores user-bundles.d entirely as soon as the legacy
# /etc/s6-overlay/s6-rc.d/user directory exists - which drops the base
# image's own services (nginx, php-fpm) and leaves the web server down -
# and it also tries to write into that legacy directory at start, which
# fails as www-data.
COPY --chmod=755 s6/user/contents.d/ /etc/s6-overlay/user-bundles.d/user/contents.d/
# If the base image still ships a legacy user bundle, fold its contents into
# user-bundles.d and drop it, so nothing is lost and nothing is ignored.
RUN UB=/etc/s6-overlay/user-bundles.d/user \
    && if [ -d /etc/s6-overlay/s6-rc.d/user ]; then \
         cp -a /etc/s6-overlay/s6-rc.d/user/contents.d/. "$UB/contents.d/" 2>/dev/null || true; \
         rm -rf /etc/s6-overlay/s6-rc.d/user /etc/s6-overlay/s6-rc.d/user2; \
       fi \
    && (test -f "$UB/type" || echo bundle > "$UB/type")

USER www-data

COPY --chown=www-data:www-data . /var/www/html
RUN mv /var/www/html/.env.example /var/www/html/.env
RUN chown www-data:www-data /var/www/html/storage/logs
RUN chown www-data:www-data /var/www/html/storage/app
RUN chown www-data:www-data /var/www/html/storage/database
RUN composer install
