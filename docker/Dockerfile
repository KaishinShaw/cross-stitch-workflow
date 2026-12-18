FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ca-certificates curl git build-essential cmake ninja-build pkg-config extra-cmake-modules \
    gettext qt6-base-dev qt6-qpa-plugins libkf6config-dev libkf6guiaddons-dev libkf6i18n-dev \
    libkf6widgetsaddons-dev libkf6xmlgui-dev libkf6kio-dev libkf6textwidgets-dev \
    libkf6doctools-dev libkf6completion-dev libkf6configwidgets-dev libmagick++-7.q16-dev \
    python3 python3-pil python3-pyqt6 liblcms2-2 poppler-utils fonts-noto-cjk \
    && dpkg-query -W > /packages.tsv && rm -rf /var/lib/apt/lists/*
WORKDIR /project
