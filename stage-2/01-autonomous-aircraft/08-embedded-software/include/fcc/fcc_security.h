#ifndef FCC_SECURITY_H
#define FCC_SECURITY_H

#include "fcc/fcc_types.h"

#define FCC_SHA256_DIGEST_SIZE 32u
#define FCC_HMAC_SHA256_DIGEST_SIZE 32u
#define FCC_COMMAND_TAG_SIZE 32u

fcc_status_t fcc_sha256(const uint8_t *data, size_t length,
                        uint8_t out[FCC_SHA256_DIGEST_SIZE]);
fcc_status_t fcc_hmac_sha256(const uint8_t *key, size_t key_length, const uint8_t *data,
                             size_t data_length, uint8_t out[FCC_HMAC_SHA256_DIGEST_SIZE]);
fcc_status_t fcc_command_tag(const uint8_t *key, size_t key_length,
                             const fcc_authenticated_command_t *command,
                             uint8_t out[FCC_COMMAND_TAG_SIZE]);
fcc_status_t fcc_command_verify(const fcc_authenticated_command_t *command, const uint8_t *key,
                                size_t key_length, uint64_t now_ms, uint32_t max_age_ms,
                                fcc_role_t expected_role, uint64_t *last_nonce);

#endif
