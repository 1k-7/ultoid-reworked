# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid
#
# This file is a part of < https://github.com/TeamUltroid/Ultroid/ >
# PLease read the GNU Affero General Public License in
# <https://github.com/TeamUltroid/pyUltroid/blob/main/LICENSE>.

import sys

from pyrogram.errors import AuthKeyDuplicated

from ..configs import Var
from . import LOGS
from .BaseClient import UltroidClient


def validate_session(session, logger=LOGS, _exit=True):
    """Validate and return a PyroBlack/Pyrogram session string or session name."""

    from strings import get_string

    if session:
        return session.strip()
    logger.exception(get_string("py_c2"))
    if _exit:
        sys.exit()
    return None


def vc_connection(udB, ultroid_bot):
    from strings import get_string

    vc_session = Var.VC_SESSION or udB.get_key("VC_SESSION")
    if vc_session and vc_session != Var.SESSION:
        LOGS.info("Starting up VcClient.")
        try:
            return UltroidClient(
                validate_session(vc_session, _exit=False),
                log_attempt=False,
                exit_on_error=False,
            )
        except (AuthKeyDuplicated, EOFError):
            LOGS.info(get_string("py_c3"))
            udB.del_key("VC_SESSION")
        except Exception as er:
            LOGS.info("While creating Client for VC.")
            LOGS.exception(er)
    return ultroid_bot
