"""Office-selected documentation templates. Jobs retain a snapshot at creation."""
ELECTRICAL = ['Voltage (V)', 'Current (A)']
GAS = ['Inlet gas pressure (in. w.c.)', 'Manifold gas pressure (in. w.c.)',
       'Temperature rise (°F)', 'External static pressure (in. w.c.)',
       'Combustion test report reference']
COOLING = ['Outdoor temperature (°C)', 'Return air temperature (°C)',
           'Supply air temperature (°C)', 'Suction pressure (psig)',
           'Liquid pressure (psig)', 'Superheat (°F)', 'Subcooling (°F)']
NOTES = ['Manufacturer limits / notes']
PREP = ['Confirm the scope, jobsite access and office instructions',
        'Document existing equipment and site conditions']
HEAT = ['Record furnace model and serial number',
        'Document venting, combustion air and drainage checks as applicable',
        'Record results of required fuel, electrical and safety checks',
        'Save heating performance readings and relevant test reports']
AC = ['Record outdoor unit and indoor coil model and serial numbers',
      'Document line set, drainage and electrical checks',
      'Record applicable leak test, evacuation and charge verification results',
      'Save cooling performance readings and startup notes']
HANDOFF = ['Record final operating status and any outstanding work',
           'Review controls, maintenance and next steps with the customer']


def template(name, kind, phases, fields):
    return dict(name=name, kind=kind, fields=fields,
                tasks=[dict(phase=phase, label=label) for phase, items in phases for label in items])


def installation(name, phases, fields, electrical=ELECTRICAL):
    return template(name, 'Installation', [('Before work', PREP)] + phases +
                    [('Handoff', HANDOFF)], fields + electrical + NOTES)


CATALOG = {
    'general': installation('General installation', [('Equipment and startup', [
        'Record installed model and serial numbers',
        'Document applicable commissioning and safety checks'])], GAS),
    'furnace': installation('Furnace installation', [('Furnace and startup', HEAT)], GAS),
    'ac': installation('AC installation', [('Cooling system and startup', AC)], COOLING),
    'combined': installation('Furnace and AC installation', [
        ('Furnace and startup', HEAT), ('Cooling system and startup', AC)],
        ['Furnace · '+x for x in GAS + ELECTRICAL]+['AC · '+x for x in COOLING + ELECTRICAL], electrical=[])
}
CATALOG['service'] = template('Service call', 'Service', [
    ('Customer concern', ['Record the reported symptoms and when they occur',
                          'Confirm equipment details and review service history']),
    ('Diagnosis and work', ['Record diagnostic findings, fault codes and measurements',
                            'Document repair approval or the customer decision',
                            'List work performed, parts used or parts still needed']),
    ('Outcome', ['Document final operating condition and applicable safety checks',
                 'Review results and any return visit with the customer'])],
    ['Reported fault / code', 'Measurement and unit', 'Expected range or reference',
     'Result after service', 'Follow-up needed'])
CATALOG['maintenance'] = template('Maintenance visit', 'Maintenance', [
    ('Inspection', ['Confirm equipment identity and maintenance scope',
                    'Document observed condition and applicable checks']),
    ('Maintenance', ['Record maintenance performed and consumables used',
                     'Record operating results and recommended follow-up']),
    ('Handoff', ['Review findings and next service with the customer'])],
    ['Equipment condition', 'Readings and units', 'Recommendations'])
CATALOG['warranty'] = template('Warranty visit', 'Warranty', [
    ('Claim', ['Record model, serial number and warranty reference',
               'Document reported problem and evidence']),
    ('Resolution', ['Record findings, authorization and claim status',
                    'Document repairs, parts or pending work']),
    ('Handoff', ['Record operating condition and explain next steps'])],
    ['Claim reference', 'Fault or measurements', 'Repair outcome'])
DEFAULTS = {item['kind']: key for key, item in CATALOG.items()}
DEFAULTS['Installation'] = 'general'

# One task per evidence card. Save a copy of these groups on each new job.
def visit(name, groups):
    spec = template(name, 'Maintenance', [(title, [task]) for title, task, fields in groups],
                    [field for _, _, fields in groups for field in fields])
    spec['sections'] = [dict(title=title, fields=fields) for title, _, fields in groups]
    return spec

PLATE = ('Rating plate', 'Verify model and serial number against the rating plate',
         ['Manufacturer', 'Model', 'Serial number'])
CO = ('Carbon monoxide (CO)', 'Document CO readings and where each sample was taken',
      ['Ambient CO (ppm)', 'Flue CO (ppm)', 'Sample location, conditions and instrument mode'])
PRESSURES = ('Pressure readings', 'Document applicable gas pressures and operating stage',
             ['Inlet gas pressure (in. w.c.)', 'Manifold gas pressure (in. w.c.)', 'Operating stage'])
REVIEW = ('Visit summary', 'Review equipment condition and next steps with the customer',
          ['Final operating condition', 'Recommendations and follow-up'])
CATALOG['furnace_maintenance'] = visit('Furnace maintenance', [
    PLATE, CO,
    ('Temperature rise', 'Record return air, supply air and temperature rise',
     ['Return air (°F)', 'Supply air (°F)', 'Temperature rise (°F)']),
    ('Motor amperage', 'Document motor current for each applicable motor',
     ['Blower motor (A)', 'Inducer motor (A)', 'Other motor and current (A)']),
    PRESSURES,
    ('Static pressure', 'Document applicable air pressure measurements',
     ['Return static (in. w.c.)', 'Supply static (in. w.c.)', 'Total external static (in. w.c.)']),
    ('Maintenance performed', 'Document filter, blower, drainage, venting and safety checks',
     ['Filter condition and size', 'Work performed and findings']), REVIEW])
CATALOG['fireplace_maintenance'] = visit('Fireplace maintenance', [
    PLATE, CO,
    ('Glass and seal', 'Record whether glass was cleaned and document seal condition',
     ['Glass cleaned or reason skipped', 'Glass and gasket condition']),
    ('Firebox and media', 'Record cleaning and condition of the firebox, logs or media',
     ['Firebox cleaning and media condition']),
    ('Pilot and burner', 'Document ignition, pilot and burner observations',
     ['Ignition and flame observations']),
    ('Venting and safety', 'Document venting, barrier and safety control checks',
     ['Venting and safety findings']),
    PRESSURES,
    ('Controls and fan', 'Record remote, switch and fan operation where fitted',
     ['Control and fan findings']), REVIEW])
