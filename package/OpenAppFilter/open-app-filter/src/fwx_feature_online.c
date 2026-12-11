// SPDX-License-Identifier: GPL-2.0-or-later
/* 无 curl 构建的占位实现：保留本地 feature.bin 加载，在线升级返回错误。 */
#include "fwx_feature_online.h"
#include <json-c/json.h>

static struct json_object *online_disabled(void)
{
    struct json_object *resp = json_object_new_object();
    struct json_object *data = json_object_new_object();
    json_object_object_add(resp, "code", json_object_new_int(4000));
    json_object_object_add(data, "error", json_object_new_string("online feature update disabled in this build"));
    json_object_object_add(resp, "data", data);
    return resp;
}

int fwx_feature_online_init(void) { return 0; }
void fwx_feature_online_cleanup(void) { }

struct json_object *fwx_api_get_feature_online_config(struct json_object *req_obj)
{
    (void)req_obj;
    return online_disabled();
}

struct json_object *fwx_api_set_feature_online_config(struct json_object *req_obj)
{
    (void)req_obj;
    return online_disabled();
}

struct json_object *fwx_api_get_feature_online_list(struct json_object *req_obj)
{
    (void)req_obj;
    return online_disabled();
}

struct json_object *fwx_api_start_feature_online_update(struct json_object *req_obj)
{
    (void)req_obj;
    return online_disabled();
}

struct json_object *fwx_api_get_feature_online_update_status(struct json_object *req_obj)
{
    (void)req_obj;
    return online_disabled();
}
