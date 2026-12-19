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

# Each row defines a distinct photo bucket. A blank photo prompt means optional.
# Keep display labels unique within each job because saved readings use the label.
def card(title, fields, photo='', task=''):
    return (title, fields.split('|'), photo, task or 'Record '+title.lower()+' and any exceptions')

plate=card('Rating plate','Manufacturer|Model|Serial number','Entire plate with model, serial and ratings legible','Match the plate to the appliance being serviced')
ambient=card('Ambient CO','Ambient CO (ppm)|Ambient sampling location','CO display and sampling location')
flue=card('Flue CO','Flue CO (ppm)|CO reporting basis and firing stage','Analyzer display showing CO, units and reporting basis')
inlet=card('Inlet gas pressure','Inlet gas pressure (in. w.c.)|Inlet test condition','Gauge at the inlet reading with units visible')
manifold=card('Manifold gas pressure','Manifold gas pressure (in. w.c.)|Manifold firing stage','Gauge showing the manifold reading at the recorded stage','Document each applicable stage with its own labelled reading or note')
gas=[ambient,flue,inlet,manifold]
burner=card('Ignition and burner','Ignition sequence and burner condition','Burner assembly and any visible defect')
vent=card('Venting and combustion air','Intake, exhaust and termination findings','Vent connections and terminations')
combustion=card('Combustion report','Oxygen (%)|Flue temperature (°F)|Analyzer report reference','Analyzer results or full printed report')
flame=card('Flame sensor','Flame signal (µA DC)','Meter display with units and decimal visible')
blower=card('Blower amps','Blower motor (A)|Blower mode or speed','Clamp meter displaying blower current')
inducer=card('Inducer amps','Inducer motor (A)','Clamp meter displaying inducer current')
volts=card('Supply voltage','Supply voltage (V)|Voltage measurement points','Meter displaying supply voltage')
rise=card('Temperature rise','Return air (°F)|Supply air (°F)|Temperature rise (°F)','Temperature displays for return and supply or the differential','Record return and supply temperatures and compare rise with the appliance documentation')
static=[card('Return static pressure','Return static (in. w.c.)','Return static reading including sign'),
        card('Supply static pressure','Supply static (in. w.c.)','Supply static reading including sign'),
        card('Total external static pressure','Total external static (in. w.c.)','Manometer differential and units')]
filters=card('Air filter','Filter dimensions|Filter condition and action','Filter before and after replacement or cleaning')
drain=card('Condensate system','Trap, drain, pump and leakage findings','Drain routing and any visible blockage or leak')
wheel=card('Blower wheel','Wheel, housing and motor condition','Blower wheel and housing')
exchanger=card('Heat exchanger','Accessible areas, inspection findings and limitations','Accessible surfaces and areas of concern')
air=[filters,wheel,blower]+static
furnace=gas+[rise,blower,inducer,volts]+static+[filters,wheel,exchanger,burner,flame,vent,drain,combustion,
 card('Heating stages','Thermostat call, stages and cycle observations'),
 card('Limit and safety controls','Control findings and test report reference','Control indications or test record')]
fireplace=gas+[card('Glass and seal','Glass cleaned or reason skipped|Glass and gasket condition','Glass before and after cleaning, plus seal condition','Document glass cleaning and inspect the visible seal'),
 card('Firebox and media','Firebox cleaning, logs and ember media findings','Firebox and media after service'),
 card('Pilot and thermocouple','Pilot assembly and thermocouple findings','Pilot assembly'),
 card('Thermopile output','Thermopile (mV)|Thermopile test condition','Millivolt meter reading'),burner,vent,
 card('Barrier and door','Screen, latches and door seal condition','Reassembled front and safety barrier'),
 card('Remote and wall switch','Control response and battery condition'),
 card('Convection fan','Fan operation and noise|Fan current (A)','Fan and meter reading')]
coil=card('Indoor coil','Evaporator condition and cleaning','Coil surface before and after service')
outdoor=card('Outdoor coil','Outdoor coil condition and cleaning','Outdoor unit and coil surfaces')
comp=card('Compressor amps','Compressor current (A)|Compressor operating mode','Compressor current display')
fan=card('Outdoor fan amps','Outdoor fan current (A)','Outdoor fan current display')
cool=[card('Outdoor conditions','Outdoor temperature (°C)|Operating mode and load'),
 card('Cooling temperatures','Return air temperature (°C)|Supply air temperature (°C)|Cooling temperature difference (°C)','Both temperature readings'),
 card('Refrigerant identification','Refrigerant type and charge method','Refrigerant label'),
 card('Suction pressure','Suction pressure (psig)','Suction gauge and units'),
 card('Liquid pressure','Liquid pressure (psig)','Liquid gauge and units'),
 card('Superheat','Superheat (°F)','Instrument showing superheat'),
 card('Subcooling','Subcooling (°F)','Instrument showing subcooling'),
 card('Line set and leak check','Insulation, joints and leak test findings','Line connections or leak report'),coil,outdoor,comp,fan,volts,drain]
capacitor=card('Run capacitor','Rated capacitance (µF)|Measured capacitance (µF)','Capacitor label and capacitance display')
reverse=[card('Heating mode','Heating supply temperature (°F)|Heating return temperature (°F)','Heating mode temperature readings'),
 card('Reversing valve','Mode change observations'),
 card('Defrost','Defrost controls and observations','Controller indications'),
 card('Backup heat','Auxiliary heat type and operation')]
zones=[card('Indoor heads','Head location, model and serial by zone','Each indoor head plate with location'),
 card('Zone performance','Zone call, airflow and discharge temperature by head','Each zone display and discharge reading'),
 card('Head filters and wheels','Head cleaning and drainage by zone','Filters, wheel and drain pan for each head')]
water=[card('Water inlet','Inlet water temperature (°F)','Cold water reading'),
 card('Hot water delivery','Outlet water temperature (°F)','Outlet temperature display'),
 card('Supply pressure','Water pressure (psi)','Water pressure gauge'),
 card('Relief and discharge','Relief device and discharge routing findings','Relief assembly and discharge line'),
 card('Water connections','Leaks, isolation valves and expansion provisions','Water connections and visible leaks')]
tank=[card('Storage tank','Tank, base, corrosion and drain findings','Tank base and drain valve'),
 card('Anode and sediment','Anode condition and sediment service notes')]
elements=[volts,card('Upper element','Upper element current (A)','Upper element current display'),
 card('Lower element','Lower element current (A)','Lower element current display'),
 card('Temperature controls','Thermostat and high limit findings')]
hydro=[card('Boiler supply','Supply water temperature (°F)','Supply display'),
 card('Boiler return','Return water temperature (°F)','Return display'),
 card('Cold system pressure','Cold pressure (psi)','Cold system gauge'),
 card('Operating pressure','Operating pressure (psi)','Operating gauge'),
 card('Circulator','Circulator amps (A)|Pump operation','Circulator meter reading'),
 card('Expansion and relief','Expansion tank, relief and air removal findings','Expansion and relief assemblies'),
 card('Heating zones','Zone calls, valve response and distribution findings')]
humid=[card('Humidity','Indoor RH (%)|Humidity setting (%)','Humidity display'),
 card('Water feed','Valve, feed and leakage findings','Water supply assembly'),
 card('Humidistat','Control response and interlock findings'),drain]
ventilation=[card('Ventilation filters','Supply and exhaust filter service','Both filter sets'),
 card('Recovery core','Core type, condition and service','Core surfaces'),
 card('Fresh air volume','Measured supply airflow (CFM)','Supply airflow display'),
 card('Exhaust volume','Measured exhaust airflow (CFM)','Exhaust airflow display'),
 card('Exterior hoods','Intake and exhaust condition','Both exterior hoods'),
 card('Ventilation controls','Speed, timer and frost control response'),drain]
duct=[card('Duct connections','Duct sealing, insulation and damage','Plenums and transitions'),
 card('Air delivery','Airflow (CFM)|Airflow measurement location','Airflow instrument display')]
equipment={
 'furnace':('Furnace',furnace),
 'fireplace':('Fireplace',fireplace),
 'ac':('AC',cool+[capacitor,filters,blower]+static),
 'heat_pump':('Ducted heat pump',cool+reverse+air),
 'mini_split':('Ductless mini-split',zones+cool+reverse[:3]),
 'tankless':('Gas tankless water heater',gas+[burner,vent,flame,drain,combustion]+water+[
 card('Inlet screen','Water filter condition and cleaning','Inlet screen after service'),
 card('Scale service','Scale findings and descaling work','Service connections and scale findings'),
 card('Water flow','Flow rate (L/min)','Flow display')]),
 'gas_tank':('Gas storage water heater',gas+[burner,vent]+water+tank),
 'electric_tank':('Electric storage water heater',elements+water+tank),
 'hybrid_water':('Heat pump water heater',water+tank+[comp,filters,coil,drain,volts,card('Water heating mode','Heat pump and auxiliary element observations')]),
 'gas_boiler':('Gas boiler',gas+[burner,vent,exchanger,combustion,drain]+hydro),
 'combi':('Combination boiler',gas+[burner,vent,exchanger,drain]+hydro+water),
 'electric_boiler':('Electric boiler',hydro+[volts,card('Element banks','Current by heating bank (A)','Heating bank current displays')]),
 'electric_furnace':('Electric furnace',air+[rise,volts,card('Heat strips','Heating stage current by bank (A)','Heat strip current displays')]),
 'air_handler':('Air handler',air+[coil,drain,volts]+duct),
 'hrv':('HRV',ventilation+[card('Heat recovery','Entering and leaving air temperatures (°C)','Temperature displays')]),
 'erv':('ERV',ventilation+[card('Energy recovery','Entering and leaving relative humidity (%)','Humidity displays')]),
 'humidifier':('Evaporative humidifier',humid+[card('Water panel','Pad size and replacement status','Pad and distribution tray'),card('Bypass damper','Damper position and airflow')]),
 'steam':('Steam humidifier',humid+[volts,card('Steam cylinder','Cylinder, scale and service life','Cylinder and display'),card('Steam distribution','Hose and distributor condition','Steam hose and distributor')]),
 'dehumidifier':('Dehumidifier',[filters,coil,comp,drain,card('Moisture removal','Inlet RH (%)|Outlet RH (%)|Control setpoint (%)','Humidity readings')]),
 'unit_heater':('Gas unit heater',gas+[burner,vent,exchanger,rise,blower,inducer]),
 'rooftop':('Gas/electric rooftop unit',gas+cool+air+[burner,exchanger,rise,card('Economizer','Outside air damper and sensor operation','Damper assembly'),card('Drive assembly','Belt, pulleys and bearings','Drive assembly')]),
 'geothermal':('Geothermal heat pump',air+[comp,coil,drain,volts]+reverse[:2]+[card('Loop temperatures','Entering loop water (°F)|Leaving loop water (°F)','Loop temperature displays'),card('Loop flow','Loop fluid and flow (L/min)','Flow instrument')]),
 'garage_radiant':('Gas radiant tube heater',gas+[burner,vent,inducer,card('Tube and reflector','Tube, reflector, hanger and clearance findings','Tube and reflector assembly')]),
 'thermostat':('Thermostat and zoning',[card('Control wiring','Terminals and equipment compatibility','Wiring and terminal designations'),card('Sensor comparison','Displayed temperature (°C)|Reference temperature (°C)','Both temperature displays'),card('Zone calls','Demand, damper and equipment response by zone','Zone panel indicators')]),
 'air_cleaner':('Air cleaner and UV system',[filters,card('Collector cells','Cell condition and cleaning','Collector assembly'),card('UV equipment','Lamp service date and indicator status','External service label and indicators'),card('Air resistance','Pressure drop (in. w.c.)','Differential gauge')]),
}
equipment.update({
 'gas_dryer':('Gas clothes dryer',[ambient,inlet,manifold,burner,card('Lint and exhaust','Lint screen, duct and exterior damper findings','Lint path and exterior outlet'),card('Drying cycle','Drum operation, heat cycle and exhaust temperature (°F)','Exhaust temperature display')]),
 'gas_range':('Gas range',[ambient,inlet,manifold,card('Cooktop','Ignition and burner observations by position','Cooktop and individual burner condition'),card('Oven and broiler','Ignition and oven temperature (°F)','Oven temperature instrument'),card('Restraint and connection','Restraint and connection findings','Accessible connection and restraint')]),
 'pool':('Gas pool or spa heater',gas+[burner,exchanger,vent,card('Pool circulation','Flow, bypass and water switch findings','Circulation plumbing'),card('Pool water temperatures','Entering water (°F)|Leaving water (°F)','Water temperature displays')]),
 'oil_furnace':('Oil furnace',[ambient,flue,combustion,vent,exchanger,rise]+air+[card('Oil burner','Nozzle, electrodes, fuel pump and filter findings','Burner identification and service record'),card('Smoke and draft','Smoke test result|Draft (in. w.c.)','Smoke sample and draft display')]),
 'electric_tankless':('Electric tankless water heater',water+[volts,card('Heating circuits','Current by circuit (A)','Circuit readings'),card('Activation flow','Flow at activation (L/min)','Flow display')]),
 'combined':('Furnace and AC',furnace+[card('Outdoor rating plate','Condenser model|Condenser serial','Outdoor unit rating plate')]+[x for x in cool if x not in furnace]+[capacitor])
})

def appliance_spec(name,kind,checks):
    start=[plate]
    end=[card('Final operation','Operating condition and outstanding concerns'),
         card('Customer handoff','Recommendations and follow-up','', 'Review findings, limitations and next steps with the customer')]
    if kind=='Service':
        start+=[card('Customer concern','Reported symptoms and timing'),card('Diagnostics','Fault codes and diagnostic findings','Fault display or affected component')]
        end.insert(0,card('Repair and retest','Authorization and work performed|Retest findings','Repair and post-service result'))
    elif kind=='Installation':
        start+=[card('Installation site','Location, supports, clearances and access','Installed equipment and surrounding clearances'),card('Connections','Applicable connections and inspection records','Completed connections')]
        if any(x[0]=='Refrigerant identification' for x in checks):
            start+=[card('Refrigeration commissioning','Leak test report|Evacuation and hold record|Final charge record','Commissioning instruments or report')]
        if inlet in checks:
            start+=[card('Fuel connection','Fuel type and leak test record','Connection and test documentation')]
        end.insert(0,card('Commissioning record','Startup sheet and applicable inspection references','Completed startup sheet'))
    elif kind=='Maintenance':
        end.insert(0,card('Maintenance work','Cleaning, consumables and parts used'))
    else:
        start+=[card('Warranty claim','Claim number and authorization|Failure description','Failed component and identification')]
        end.insert(0,card('Warranty outcome','Replacement part and claim disposition','Replacement label or documented disposition'))
    if name=='Furnace' and kind=='Maintenance':
        checks=gas+[rise,blower,inducer,volts]+static+[
            card('Filter and blower wheel','Filter size, action and wheel condition','Filter and blower wheel before and after service'),
            exchanger,burner,flame,
            card('Venting and drainage','Combustion air, venting, trap and drain findings','Vent connections, terminations and condensate routing'),
            combustion,
            card('Heating and safety controls','Stages, safety controls and test reference','Control indications or test record')]
        end=[card('Service and handoff','Work performed, final condition and follow-up','',
                  'Review findings and outstanding work with the customer')]
    groups=start+checks+end
    spec=template(name+' '+kind.lower(),kind,[(title,[task]) for title,fields,photo,task in groups],
                  [f for _,fields,_,_ in groups for f in fields])
    spec['sections']=[dict(title=t,fields=fields,photo=photo) for t,fields,photo,_ in groups]
    return spec

for code,(name,checks) in equipment.items():
    for kind in ('Maintenance','Installation','Service','Warranty'):
        key=code if kind=='Installation' and code in ('ac','furnace','combined') else code+'_'+kind.lower()
        CATALOG[key]=appliance_spec(name,kind,checks)
