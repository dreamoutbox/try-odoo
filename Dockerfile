FROM rust:1-slim AS rust-builder

WORKDIR /build
COPY rust/compute_ffi /build
RUN cargo test --release && cargo build --release

FROM odoo:20

USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

COPY --from=rust-builder /build/target/release/libodoo_rust_compute.so /usr/local/lib/libodoo_rust_compute.so
RUN ldconfig

USER odoo
