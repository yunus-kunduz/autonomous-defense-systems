#include "fcc/fcc_security.h"

#include <string.h>

#define SHA256_BLOCK_SIZE 64u

typedef struct {
    uint32_t state[8];
    uint64_t bit_length;
    uint8_t buffer[SHA256_BLOCK_SIZE];
    size_t buffer_length;
} sha256_ctx_t;

static const uint32_t SHA256_K[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u,
    0xab1c5ed5u, 0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu,
    0x9bdc06a7u, 0xc19bf174u, 0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu,
    0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau, 0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u,
    0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu,
    0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u, 0xa2bfe8a1u, 0xa81a664bu,
    0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u, 0x19a4c116u,
    0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u,
    0xc67178f2u,
};

static uint32_t rotr32(uint32_t value, uint32_t shift)
{
    return (value >> shift) | (value << (32u - shift));
}

static void sha256_transform(sha256_ctx_t *ctx, const uint8_t block[SHA256_BLOCK_SIZE])
{
    uint32_t schedule[64];
    uint32_t a;
    uint32_t b;
    uint32_t c;
    uint32_t d;
    uint32_t e;
    uint32_t f;
    uint32_t g;
    uint32_t h;
    uint32_t index;
    uint32_t s0;
    uint32_t s1;
    uint32_t temp1;
    uint32_t temp2;

    for (index = 0u; index < 16u; index++) {
        schedule[index] = ((uint32_t)block[4u * index] << 24) |
                          ((uint32_t)block[(4u * index) + 1u] << 16) |
                          ((uint32_t)block[(4u * index) + 2u] << 8) |
                          (uint32_t)block[(4u * index) + 3u];
    }
    for (index = 16u; index < 64u; index++) {
        s0 = rotr32(schedule[index - 15u], 7u) ^ rotr32(schedule[index - 15u], 18u) ^
             (schedule[index - 15u] >> 3);
        s1 = rotr32(schedule[index - 2u], 17u) ^ rotr32(schedule[index - 2u], 19u) ^
             (schedule[index - 2u] >> 10);
        schedule[index] = schedule[index - 16u] + s0 + schedule[index - 7u] + s1;
    }
    a = ctx->state[0];
    b = ctx->state[1];
    c = ctx->state[2];
    d = ctx->state[3];
    e = ctx->state[4];
    f = ctx->state[5];
    g = ctx->state[6];
    h = ctx->state[7];
    for (index = 0u; index < 64u; index++) {
        s1 = rotr32(e, 6u) ^ rotr32(e, 11u) ^ rotr32(e, 25u);
        temp1 = h + s1 + ((e & f) ^ ((~e) & g)) + SHA256_K[index] + schedule[index];
        s0 = rotr32(a, 2u) ^ rotr32(a, 13u) ^ rotr32(a, 22u);
        temp2 = s0 + ((a & b) ^ (a & c) ^ (b & c));
        h = g;
        g = f;
        f = e;
        e = d + temp1;
        d = c;
        c = b;
        b = a;
        a = temp1 + temp2;
    }
    ctx->state[0] += a;
    ctx->state[1] += b;
    ctx->state[2] += c;
    ctx->state[3] += d;
    ctx->state[4] += e;
    ctx->state[5] += f;
    ctx->state[6] += g;
    ctx->state[7] += h;
}

static void sha256_init(sha256_ctx_t *ctx)
{
    ctx->state[0] = 0x6a09e667u;
    ctx->state[1] = 0xbb67ae85u;
    ctx->state[2] = 0x3c6ef372u;
    ctx->state[3] = 0xa54ff53au;
    ctx->state[4] = 0x510e527fu;
    ctx->state[5] = 0x9b05688cu;
    ctx->state[6] = 0x1f83d9abu;
    ctx->state[7] = 0x5be0cd19u;
    ctx->bit_length = 0u;
    ctx->buffer_length = 0u;
}

static fcc_status_t sha256_update(sha256_ctx_t *ctx, const uint8_t *data, size_t length)
{
    size_t index = 0u;

    if ((data == NULL) && (length > 0u)) {
        return FCC_ERR_ARGUMENT;
    }
    if (length > ((UINT64_MAX - ctx->bit_length) / 8u)) {
        return FCC_ERR_RANGE;
    }
    ctx->bit_length += (uint64_t)length * 8u;
    while (index < length) {
        size_t remaining = length - index;
        size_t space = SHA256_BLOCK_SIZE - ctx->buffer_length;
        size_t take = (remaining < space) ? remaining : space;
        size_t copy_index;

        for (copy_index = 0u; copy_index < take; copy_index++) {
            ctx->buffer[ctx->buffer_length + copy_index] = data[index + copy_index];
        }
        ctx->buffer_length += take;
        index += take;
        if (ctx->buffer_length == SHA256_BLOCK_SIZE) {
            sha256_transform(ctx, ctx->buffer);
            ctx->buffer_length = 0u;
        }
    }
    return FCC_OK;
}

static void sha256_final(sha256_ctx_t *ctx, uint8_t out[FCC_SHA256_DIGEST_SIZE])
{
    uint64_t bit_length = ctx->bit_length;
    size_t index = ctx->buffer_length;
    size_t out_index;

    ctx->buffer[index] = 0x80u;
    index++;
    if (index > 56u) {
        while (index < SHA256_BLOCK_SIZE) {
            ctx->buffer[index] = 0u;
            index++;
        }
        sha256_transform(ctx, ctx->buffer);
        index = 0u;
    }
    while (index < 56u) {
        ctx->buffer[index] = 0u;
        index++;
    }
    for (out_index = 0u; out_index < 8u; out_index++) {
        ctx->buffer[56u + out_index] = (uint8_t)((bit_length >> (56u - (8u * out_index))) & 0xFFu);
    }
    sha256_transform(ctx, ctx->buffer);
    for (out_index = 0u; out_index < 8u; out_index++) {
        out[4u * out_index] = (uint8_t)((ctx->state[out_index] >> 24) & 0xFFu);
        out[(4u * out_index) + 1u] = (uint8_t)((ctx->state[out_index] >> 16) & 0xFFu);
        out[(4u * out_index) + 2u] = (uint8_t)((ctx->state[out_index] >> 8) & 0xFFu);
        out[(4u * out_index) + 3u] = (uint8_t)(ctx->state[out_index] & 0xFFu);
    }
}

fcc_status_t fcc_sha256(const uint8_t *data, size_t length,
                        uint8_t out[FCC_SHA256_DIGEST_SIZE])
{
    sha256_ctx_t ctx;
    fcc_status_t status;

    if ((out == NULL) || ((data == NULL) && (length > 0u))) {
        return FCC_ERR_ARGUMENT;
    }
    sha256_init(&ctx);
    status = sha256_update(&ctx, data, length);
    if (status != FCC_OK) {
        return status;
    }
    sha256_final(&ctx, out);
    return FCC_OK;
}

fcc_status_t fcc_hmac_sha256(const uint8_t *key, size_t key_length, const uint8_t *data,
                             size_t data_length, uint8_t out[FCC_HMAC_SHA256_DIGEST_SIZE])
{
    uint8_t key_block[SHA256_BLOCK_SIZE];
    uint8_t inner_pad[SHA256_BLOCK_SIZE];
    uint8_t outer_pad[SHA256_BLOCK_SIZE];
    uint8_t inner_hash[FCC_SHA256_DIGEST_SIZE];
    sha256_ctx_t ctx;
    fcc_status_t status;
    size_t index;

    if ((out == NULL) || ((key == NULL) && (key_length > 0u)) ||
        ((data == NULL) && (data_length > 0u))) {
        return FCC_ERR_ARGUMENT;
    }
    for (index = 0u; index < SHA256_BLOCK_SIZE; index++) {
        key_block[index] = 0u;
    }
    if (key_length > SHA256_BLOCK_SIZE) {
        status = fcc_sha256(key, key_length, inner_hash);
        if (status != FCC_OK) {
            return status;
        }
        for (index = 0u; index < FCC_SHA256_DIGEST_SIZE; index++) {
            key_block[index] = inner_hash[index];
        }
    } else {
        for (index = 0u; index < key_length; index++) {
            key_block[index] = key[index];
        }
    }
    for (index = 0u; index < SHA256_BLOCK_SIZE; index++) {
        inner_pad[index] = (uint8_t)(key_block[index] ^ 0x36u);
        outer_pad[index] = (uint8_t)(key_block[index] ^ 0x5cu);
    }
    sha256_init(&ctx);
    status = sha256_update(&ctx, inner_pad, SHA256_BLOCK_SIZE);
    if (status == FCC_OK) {
        status = sha256_update(&ctx, data, data_length);
    }
    if (status != FCC_OK) {
        return status;
    }
    sha256_final(&ctx, inner_hash);
    sha256_init(&ctx);
    status = sha256_update(&ctx, outer_pad, SHA256_BLOCK_SIZE);
    if (status == FCC_OK) {
        status = sha256_update(&ctx, inner_hash, FCC_SHA256_DIGEST_SIZE);
    }
    if (status != FCC_OK) {
        return status;
    }
    sha256_final(&ctx, out);
    return FCC_OK;
}

static void encode_u32_be(uint8_t *out, uint32_t value)
{
    out[0] = (uint8_t)((value >> 24) & 0xFFu);
    out[1] = (uint8_t)((value >> 16) & 0xFFu);
    out[2] = (uint8_t)((value >> 8) & 0xFFu);
    out[3] = (uint8_t)(value & 0xFFu);
}

static void encode_u64_be(uint8_t *out, uint64_t value)
{
    size_t index;

    for (index = 0u; index < 8u; index++) {
        out[index] = (uint8_t)((value >> (56u - (8u * index))) & 0xFFu);
    }
}

fcc_status_t fcc_command_tag(const uint8_t *key, size_t key_length,
                             const fcc_authenticated_command_t *command,
                             uint8_t out[FCC_COMMAND_TAG_SIZE])
{
    uint8_t canonical[24];

    if ((command == NULL) || (out == NULL) || ((key == NULL) && (key_length > 0u))) {
        return FCC_ERR_ARGUMENT;
    }
    encode_u32_be(&canonical[0], command->action);
    encode_u32_be(&canonical[4], command->role);
    encode_u64_be(&canonical[8], command->timestamp_ms);
    encode_u64_be(&canonical[16], command->nonce);
    return fcc_hmac_sha256(key, key_length, canonical, sizeof(canonical), out);
}

static bool constant_time_equal(const uint8_t *left, const uint8_t *right, size_t length)
{
    uint8_t difference = 0u;
    size_t index;

    for (index = 0u; index < length; index++) {
        difference |= (uint8_t)(left[index] ^ right[index]);
    }
    return difference == 0u;
}

fcc_status_t fcc_command_verify(const fcc_authenticated_command_t *command, const uint8_t *key,
                                size_t key_length, uint64_t now_ms, uint32_t max_age_ms,
                                fcc_role_t expected_role, uint64_t *last_nonce)
{
    uint8_t expected_tag[FCC_COMMAND_TAG_SIZE];
    fcc_status_t status;

    if ((command == NULL) || (key == NULL) || (key_length == 0u)) {
        return FCC_ERR_ARGUMENT;
    }
    if ((command->action < (uint32_t)FCC_CMD_OVERRIDE) ||
        (command->action > (uint32_t)FCC_CMD_RESET_LATCH)) {
        return FCC_ERR_ARGUMENT;
    }
    if (command->role != (uint32_t)expected_role) {
        return FCC_ERR_AUTH;
    }
    if (command->timestamp_ms > now_ms) {
        return FCC_ERR_STALE;
    }
    if ((now_ms - command->timestamp_ms) > (uint64_t)max_age_ms) {
        return FCC_ERR_STALE;
    }
    if ((last_nonce != NULL) && (command->nonce <= *last_nonce)) {
        return FCC_ERR_REPLAY;
    }
    status = fcc_command_tag(key, key_length, command, expected_tag);
    if (status != FCC_OK) {
        return status;
    }
    if (!constant_time_equal(expected_tag, command->tag, FCC_COMMAND_TAG_SIZE)) {
        return FCC_ERR_AUTH;
    }
    if (last_nonce != NULL) {
        *last_nonce = command->nonce;
    }
    return FCC_OK;
}
