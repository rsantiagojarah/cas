"""Puntos de entrada del flujo de muros, con composición diferida."""


def handle_muro_report(args):
    from axis.cli.muros_saved import all_reports

    return all_reports(args)


def handle_muro_multi(args):
    from axis.cli.muros_saved import saved_design

    return saved_design(args)


def handle_muro_multi_report(args):
    from axis.cli.muros_saved import saved_design

    return saved_design(args, report=True)


def handle_muro_etabs_diseno(args):
    from axis.cli.muros_etabs import design_from_etabs

    return design_from_etabs(args)
