"""Category-specific prompts; guidance never assesses resident priority."""
from django.utils.translation import gettext as _


def category_guidance():
    return {
        "roads": {"heading": _("Tell us about the road problem."), "title": _("Pothole near the library entrance"),
            "example": _("Describe the damage, which side of the road it affects and a nearby landmark. Estimate its size only if safe."),
            "specific": _("Pothole, damaged pavement or road surface"), "hint": _("Where is the damage? Can people pass safely?")},
        "water": {"heading": _("Tell us about the water problem."), "title": _("Water leaking beside the pavement"),
            "example": _("Say where the water is coming from, whether it is flowing continuously and what area is affected."),
            "specific": _("Burst pipe, leaking meter or blocked drain"), "hint": _("Is water pooling or reaching homes or the road?")},
        "electricity": {"heading": _("Tell us about the electrical problem."), "title": _("Streetlight out near the bus stop"),
            "example": _("Describe the light or supply problem, any visible asset number and how many properties or lights are affected. Stay away from exposed wires."),
            "specific": _("Streetlight, power outage or damaged cable"), "hint": _("When did you notice it? Is one light or the whole street affected?")},
        "waste": {"heading": _("Tell us about the waste problem."), "title": _("Dumped rubbish blocking the footpath"),
            "example": _("Describe the type and amount of waste, where it is and whether it blocks access. Do not touch unknown or hazardous materials."),
            "specific": _("Illegal dumping, overflowing bin or missed collection"), "hint": _("What has been left here? Is access blocked?")},
        "parks": {"heading": _("Tell us about the park problem."), "title": _("Broken swing at the neighbourhood park"),
            "example": _("Name the park or public space and describe the damaged equipment, overgrowth or maintenance needed."),
            "specific": _("Play equipment, fallen tree or overgrown space"), "hint": _("Which part of the park needs attention? Is equipment unsafe?")},
        "traffic": {"heading": _("Tell us about the traffic problem."), "title": _("Traffic signal not working at the junction"),
            "example": _("Name the intersection, direction of travel and the signal or sign affected. Describe what you observed from a safe place."),
            "specific": _("Traffic signal, missing sign or road marking"), "hint": _("Which direction or lane is affected? Is the signal off or stuck?")},
        "transport": {"heading": _("Tell us about the transport problem."), "title": _("Damaged shelter at the taxi stop"),
            "example": _("Name the stop, station or route and explain the access, shelter or public transport facility problem."),
            "specific": _("Bus stop, taxi rank or station access"), "hint": _("Which stop or route is affected? Can passengers still use it?")},
        "gas": {"heading": _("Tell us about the gas concern."), "title": _("Damaged gas infrastructure near the pavement"),
            "example": _("Describe what you noticed and the location from a safe distance. For a suspected leak or immediate danger, move away and contact emergency services first."),
            "specific": _("Damaged pipe or suspected leak"), "hint": _("Describe visible damage without approaching or testing the equipment.")},
    }
