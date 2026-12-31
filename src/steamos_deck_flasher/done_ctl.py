"""Done-page content with no GUI dependency: what to show after the write, and whether it was only a simulation."""
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

from . import i18n
from .wizard import FAMILIES, WizardController

OPTIONS = (("done_opt_reimage", "done_opt_reimage_d"), ("done_opt_repair", "done_opt_repair_d"),
           ("done_opt_tools", "done_opt_tools_d"))
DECK_STEPS = tuple("done_deck_%d" % i for i in range(1, 5))
OTHER_STEPS = tuple("done_other_%d" % i for i in range(1, 5))


@dataclass(frozen=True)
class DoneView:
    family: str
    simulated: bool
    title_key: str
    banner_key: str                          # i18n key of the banner (simulation notice or real-write confirmation)
    boot_title_key: str
    steps: Tuple[str, ...]                   # i18n keys, in order
    options: Tuple[Tuple[str, str], ...]     # (name key, description key)
    notes: Tuple[str, ...]                   # i18n keys shown under the options
    help_url: str


class DoneController:
    """`simulated` says whether the write that just finished was a simulation (the write page's controller knows).
    When unknown the page assumes simulation, so it never claims a drive was written when it may not have been."""

    def __init__(self, wizard: WizardController, simulated: Optional[Callable[[], bool]] = None):
        self.wizard = wizard
        self._simulated = simulated

    @property
    def simulated(self) -> bool:
        return True if self._simulated is None else bool(self._simulated())

    @property
    def family(self) -> str:
        f = self.wizard.state.family
        return f if f in FAMILIES else "deck"

    def family_name(self, lang: str = "en") -> str:
        return i18n.t("family_" + self.family, lang)

    def device_text(self) -> str:
        d = self.wizard.state.device
        return "%s (%s)" % (d.label(), d.id) if d is not None else "-"

    def view(self) -> DoneView:
        fam, sim = self.family, self.simulated
        notes = ()
        if fam != "deck":
            notes += ("done_note_other",)
        if fam == "frame":
            notes += ("done_note_frame_qdl",)
        return DoneView(fam, sim, "done_title_sim" if sim else "done_title_real",
                        "done_banner_sim" if sim else "done_banner_real",
                        "done_boot_title_sim" if sim else "done_boot_title",
                        DECK_STEPS if fam == "deck" else OTHER_STEPS, OPTIONS, notes, i18n.RECOVERY_HELP_URL)

    def text(self, key: str, lang: str = "en") -> str:
        return i18n.t(key, lang, name=self.family_name(lang), device=self.device_text(), url=i18n.RECOVERY_HELP_URL)

    def start_over(self) -> None:
        self.wizard.reset()
