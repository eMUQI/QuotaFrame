#include <stdbool.h>

#include "host/ble_hs.h"
#include "host/ble_gap.h"

bool usage_ble_nimble_ready(bool connected)
{
    return ble_hs_synced() && (ble_gap_adv_active() || connected);
}
