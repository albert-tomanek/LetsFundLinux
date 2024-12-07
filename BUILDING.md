# Building and running the flatpak

mkdir flatpak-build/
flatpak-builder flatpak-build/ app.yml --force-clean --install --user
flatpak run com.github.alberttomanek.letsfundlinux

# Development

The `letsfundlinux` command is created by filling the template in `src/letsfundlinux.in` and saving it in '${base}/bin'.
For running the source tree in-place (during dev'mt) you can run `src/letsfundlinux.dev`.
For developing from whithin a flatpak environment, run
`flatpak run --devel --command=sh --filesystem=home com.github.alberttomanek.letsfundlinux`
and then in that shell run
`env GI_TYPELIB_PATH=/app/lib64/girepository-1.0 LD_LIBRARY_PATH=/app/lib64 ./src/letsfundlinux.dev-flatpak`