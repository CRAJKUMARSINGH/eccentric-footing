#-------------------------------------------------------------------------------
# Name:        py_Units4Excel
# Purpose:     Call eval and sympy units functions from Excel
#
# Author:      Doug Jenkins
#
# Created:     15/11/2026
# Copyright:   (c)  Interactive Design Services Pty Ltd 2014-2026
# Licence:     GNU General Public Licence
#-------------------------------------------------------------------------------
# 12/08/2025 commented out import scipy.constants and the function using it (lines 848-863).

import numpy as np
import scipy.optimize as sopt
import matplotlib.pyplot as plt
# from matplotlib import colors

from sympy import sympify, symbols, Lambda, N, solve, Eq, S, pi, Integral, integrate
from sympy.core.sympify import kernS
from sympy.parsing.sympy_parser import parse_expr
import sympy.physics.units as su 
try:
    from sympy.physics.units.systems.si import dimsys_SI
    from sympy.physics.units.quantities import Quantity
except:
    pass

try:
    import pint
    ur = pint.UnitRegistry(system='mks')

    # import scipy.constants as spc

    from fractions import Fraction
except:
    pass

from mpmath import mp, fp, mpmathify #sin, cos, tan, cot, asin, acos, atan, atan2, acot, chop, log
from numpy import  sin, cos, tan, arcsin, arccos, arctan, arctan2, exp, log, log10


try:
    from pyxll import xl_func, xl_arg, xl_return
    from pyxll import plot #xl_menu, get_active_object, xl_app, xl_macro
except:
    pass

import win32com.client
import win32api

m2in = 39.370078740157481
in2m = 0.0254

def exp_py(str):
    str = str.replace('^', '**')
    # str = str.replace('=', '')
    return str
       
@xl_func
@xl_arg('UnitA', 'numpy_array<var>', ndim=2)
def py_AddUnits(UnitA, ReplaceExisting = False):
    nrows, ncols = UnitA.shape
    # resa = np.zeros(nrows, dtype = object)
    for i in range(0, nrows):
        NewU, BaseU, Fact = UnitA[i,0:3]
        if NewU in ur == False or ReplaceExisting == True:
            newunit = (NewU + ' = ' + str(Fact) + ' * ' + BaseU)
            for j in range(3, ncols):
                if UnitA[i,j] != None:
                    newunit = newunit + ' = ' + UnitA[i, j]
            ur.define(newunit)

    return  'new units created'

@xl_func
@xl_arg('UnitName', 'str')
def py_UnitDefined(UnitName):
    if UnitName in ur:
        return 'Defined'
    else:
        return "Not defined"


@xl_func(category = "Eval-Units")
@xl_arg('syms', 'numpy_array<str>', ndim=1)
@xl_arg('vals', 'numpy_array<float>', ndim=1)
@xl_arg('limits', 'numpy_array<float>', ndim=1)
@xl_arg('out', 'int')
def py_Eval(func, syms = [], vals = [], out = 1, limits = []):
    """
Evaluate a function passed as a string using eval

:param func: Function to evaluate
:param syms: Function parameter list; single row or column
:param vals: Parameter values, single row or column
:param out: 0 to return the function with values substituted for variables, 1 (default) to return evaluated function
    """
    func = exp_py(func.lstrip())
    if out < -3: return func
    if out < 1:
        # spysyms = [symbols(sym) for sym in syms]
        valdict = dict(zip(syms, vals))
        # for sym, val in valdict.items():
        #     func = func.replace(sym, str(val))
        # return func
        if out < -2: return valdict
        sfunc2 = parse_expr(func)
        if out < -1: return str(sfunc2)
        func3 = sfunc2.subs(valdict)
        # if out < 0: return eval(.join(syms) +': ' + func)
        return str(func3)
    else:
        if len(syms) == 0:
            return sympify(func)
        else:
            f = eval('lambda ' + ', '.join(syms) +': ' + func )
            return f(*vals)
        

@xl_func(category = "Eval-Units")
@xl_arg('datrange', 'numpy_array<var>')
@xl_arg('rtnunit', 'str')
@xl_arg('adddat', 'numpy_array<var>')
@xl_return('var[][]')
def py_Evalu(func, datrange, rtnunit = '', adddat = []):
    """
Unit based evaluation of a function passed as a string 

:param func: Function to evaluate
:param datrange: 3 column range listing symbols, values and units
:param rtnunit: Optional units of return value; default = Base SI units
:param adddat: Optional 3 column range with additional symbols, values and units 
    """    
    syms  = datrange[:,0]
    fvals = datrange[:,1]
    if datrange.shape[1] > 2:
        funits = datrange[:,2]
    else:
        return py_Eval(func, syms, fvals)
    
    if len(adddat) != 0:
       # adddat =np.asarray(adddat, dtype= object)
        syms = np.concatenate((syms, adddat[:,0]))
        fvals = np.concatenate((fvals, adddat[:,1]))
        funits = np.concatenate((funits, adddat[:,2]))

    # Convert ^ to **, and remove leading =
    func = exp_py(func)

    rtnunit = exp_py(rtnunit)

    i=0
    #fvmag = np.zeros(len(fvals), dtype = str)
    for funit in funits:
        if funit == None: funit = ' '
        if type(funit) == str and funit != '':
            funit = funit.replace('.','*')
            funit = getattr(ur, funit)
            fvals[i] = fvals[i]*funit
        i=i+1
    
    f = eval('lambda ' + ', '.join(syms) +': ' + func )
    rtn = f(*fvals)
    
    if rtnunit != '':    
        rtn = rtn.to(rtnunit)
        rtn = float(rtn.magnitude)
    else:
        try:
            rtn = rtn.to_base_units()
            rtnustr = str(rtn.units).replace(' ** ','^')
            rtn = [[float(rtn.magnitude), rtnustr]] 
        except:
            return [[rtn]]
    try:

        return rtn
    except:
        return [rtn]

@xl_func(category = "Eval-Units")
@xl_arg('param', 'str')
@xl_arg('vals', 'numpy_array', ndim=1)
#@xl_return('numpy_array', ndim=1)
def py_EvalR(sfunc, param = '', vals = ''):
    """
Evaluate a function passed as a string with a range of input values

:param sfunc: Function to evaluate
:param param: Function parameter; text or single cell
:param vals: Parameter values, single row or column
    """
    #for p, v in zip(param, vals):
    locals()[param] = vals
    res =  eval(sfunc)
    return np.array([res])

@xl_func(category = "Eval-Units")
@xl_arg('xvals', 'float[][]')
@xl_arg('varnames', 'str[]')
@xl_arg('param', 'str[]')
@xl_arg('vals', 'float[]')
@xl_return('numpy_column')
def py_EvalA(sfunc, xvals, varnames, param, vals):
    """
Evaluate a fuction passed as a string with a 2D range of input values and fixed value parameters

:param sfunc: Function to evaluate
:param xvals: Values of variables, 1 column for each
:param varnames: Variable names,  , single column or row
:param param: Function fixed parameters, single column or row
:param vals: Parameter values, single column or row
    """

    func = sfunc.replace('^','**')
    func = func.replace('=','')
    for z,y in zip(param,vals):
        globals()[z] = y
    numx = len(xvals)
    numvar = len(xvals[0])
    resa = np.zeros(numx)
    for i in range(0, numx):
        for j in range(0, numvar):
            globals()[varnames[j]] = xvals[i][j]
        resa[i] = eval(func)
    return resa


@xl_func(category = "Eval-Units")
@xl_arg('xname', 'str[]')
@xl_arg('xrange', 'float[][]')
@xl_arg('varnames', 'str[]')
@xl_arg('param', 'str[]')
@xl_arg('vals', 'float[]')
@xl_return('numpy_array')
def py_EvalRange(sfunc, xname, xrange, param, vals):
    """
Evaluate a fuction passed as a string with a specified range of x variables and number of output points

:param sfunc: Function to evaluate
:param xname: Name of function x variable
:param xrange: Limits of x variables and number of output points
:param varnames: Variable names, single column or row
:param param: Function fixed parameters, single column or row
:param vals: Parameter values, single column or row
    """

    func = sfunc.replace('^','**')
    func = func.replace('=','')
    # for z,y in zip(param,vals):
    #     locals()[z] = y
    varname = [xname][0]
    minx = xrange[0][0]
    maxx = xrange[0][1]
    numx = int(xrange[0][2])
    # numvar = len(xname[0])
    xvals = np.linspace(minx, maxx, numx).reshape(-1,1)
    rtn = np.zeros((numx, 2))
    rtn[:,0] = xvals[:,0]
    xvals = xvals.tolist()
    resa = py_EvalA(sfunc, xvals, varname, param, vals)
    rtn[:,1] = resa[:]
    
    return rtn

@xl_func(category = "Eval-Units")
@xl_arg('xname', 'str[]')
@xl_arg('xrange', 'float[][]')
@xl_arg('varnames', 'str[]')
@xl_arg('param', 'str[]')
@xl_arg('vals', 'float[]')
@xl_return('str')
def py_Plotfunc(sfunc, xname, xrange, param = [], vals = []):
    """
Evaluate and plot a fuction passed as a string with a specified range of x variables and number of output points

:param sfunc: Function to evaluate
:param xname: Name of function x variable
:param xrange: Limits of x variables and number of output points
:param varnames: Variable names, single column or row
:param param: Function fixed parameters, single column or row
:param vals: Parameter values, single column or row
    """
    xy = py_EvalRange(sfunc, xname, xrange, param, vals)
    py_PlotXY(xy)
    sfunc2 = py_Eval(sfunc, param, vals, 0)
    return sfunc2

def py_PlotXY(xy, EqualAx = False):
    x = xy[:,0]
    y = xy[:,1]

        # Create the figure and plot the data
    fig, ax = plt.subplots()
    if EqualAx: plt.axis('equal')
    ax.plot(x, y)

    # ax.set(xlabel=xax, ylabel=yax,title=title)
    ax.grid()
    
    # Display the figure in Excel
    plot(fig)
    return ''

@xl_func(category = "Eval-Units")
@xl_arg('Cenrad', 'numpy_array<float>', ndim=1)
@xl_arg('ang_range', 'numpy_array<float>', ndim=1)
def py_PlotCirc(Cenrad, ang_range):
    Xc, Yc = Cenrad[0:2]
    r = Cenrad[2]
    ang1, ang2 = ang_range[0:2]
    n = int(ang_range[2])
    angvals = np.linspace(ang1, ang2, n)
    sinangs = np.sin(angvals)
    cosangs = np.cos(angvals)
    xy = np.zeros((n,2))
    xy[:,0] = cosangs[:]*r +Xc
    xy[:,1] = sinangs[:]*r +Yc

    py_PlotXY(xy, True)
    return 'Centre = ' + str(Xc) + ', ' + str(Yc)  + ', r = ' + str(round(r, 3))

@xl_func(category = "Eval-Units")
@xl_arg('Quadabc', 'numpy_array<float>', ndim=1)
@xl_arg("EqualAx", 'bool')
@xl_arg("DecPlace", 'int')
def py_PlotCarlyle(Quadabc, EqualAx = True, DecPlace = 3):
    a, b, c = Quadabc[:]
    if b**2 - 4*a*c < 0:
        return 'No real solutions'
    xdiff = (b**2 - 4*a*c)**0.5
    x1 = (-b - xdiff)/(2*a)
    x2 = (-b + xdiff)/(2*a)
    roots = [x1, x2]
    xlabels = ['x = ' + str(round(num,DecPlace)) for num in roots]
    if b < 0:
        btxt = str(b)
    else:
        btxt = "+ " + str(b)
    if c < 0:
        ctxt = str(c)
    else:
        ctxt = "+ " + str(c)
    head = "Carlyle's Circle for y = " + str(a) + "x^2 " + btxt + "x " + ctxt
    n = 40
    s = -b/a
    p = c/a
    Xcen = s/2
    Ycen = 1 + (p-1)/2
    r = ((s**2 + (p-1)**2)**0.5)/2
    xmin = (Xcen - r)
    xmax = (Xcen + r)
    xquad = np.linspace(xmin, xmax, n)
    yquad = np.zeros(n)
    for i in range(0, n): 
        x = xquad[i]
        yquad[i] = a*x**2+b*x+c
    angvals = np.linspace(0, np.pi*2, n*2)
    sinangs = np.sin(angvals)
    cosangs = np.cos(angvals)
    xcirc = np.zeros(n*2)
    ycirc = np.zeros(n*2)
    xcirc[:] = cosangs[:]*r +Xcen
    ycirc[:] = sinangs[:]*r +Ycen

    xdiam = [0, s]
    ydiam = [1, p]
    labels = [' 0, 1', ' -b/a, c/a']

    fig, ax = plt.subplots()
    ax.plot(xquad, yquad, 'r', xcirc, ycirc, 'b', xdiam, ydiam, 'g')
    plt.grid(True)
    plt.title(head)
    if EqualAx: plt.axis('equal')
    for i in range(2):
        plt.text(xdiam[i], ydiam[i], labels[i], fontsize = 10, ha = 'left', va = 'top')
    plt.text(roots[0], 0, xlabels[0], fontsize = 10, ha = 'left', va = 'bottom')
    plt.text(roots[1], 0, xlabels[1], fontsize = 10, ha = 'left', va = 'top')
# Optionally customize the grid
    plt.grid(color='gray', linestyle='--', linewidth=0.5)
    plot(fig)
    return ' Function roots are ' + xlabels[0] + ' and ' + xlabels[1]

@xl_func(category = "Eval-Units")
@xl_arg('datrange', 'numpy_array<var>', ndim=2)
@xl_arg('rtnunits', 'numpy_array<str>', ndim=1)
@xl_arg('OutCols', 'int')
@xl_return('numpy_array<var>')
def py_ConvertA(datrange, rtnunits = [], OutCols = 2):
    
    nvals = datrange.shape[0]
    if len(rtnunits) == 0: rtnunits = np.empty(nvals, dtype = str)
    rtna = np.zeros((datrange.shape[0],OutCols), dtype=object)
    
    if datrange.shape[1] > 1:
        fvals = np.asarray(datrange[:,0], dtype= np.float64)
        nunits = nvals
        funits = np.asarray(datrange[:,1], dtype = 'str')
    else:
        fvals = np.asarray(datrange[1:,0], dtype= np.float64)
        nunits = 1
        funit = datrange[0,0]
        funit = funit.replace('.','*')
        funit = getattr(ur, funit)
        try:
            rtnunit = rtnunits[0].replace('.','*')
            rtnunit = exp_py(rtnunit)
            rtnunit = getattr(ur, rtnunit)
        except:
            if type(rtnunits[0]) != '':
                return np.array(["Return unit not recognised"])
            else:
                rtnunit = (1.0*funit).to_base_units().units
    #return rtna.shape
    
    for i in range(0, nvals):
        
        if nunits > 1:
            funit = funits[i]
            
            if type(funit) == np.str_ and funit != '':
                funit = funit.replace('.','*')
                #return np.array([funit])
                
                try:
                    funit = getattr(ur, funit)
                    if rtnunits[i] == '':
                        rtnunit = (1.0*funit).to_base_units().units
                    else:
                        rtnunit = rtnunits[i].replace('.','*')
                        rtnunit = exp_py(rtnunit)
                        rtnunit = getattr(ur, rtnunit)
                except:
                    if type(rtnunits[i]) == np.str_:
                        rtna[i,0] = np.array(["Return unit not recognised"])
                    else:
                        rtnunit = (1.0*funit).to_base_units().units
        
        try:
            rtna[i,0] = float((fvals[i]*funit).to(rtnunit).magnitude)
        except:
            rtna[i,0] = ''
        if OutCols > 1:    
            try:
                rtna[i,1] = str(rtnunit).replace(' ** ','^')
            except:
                rtna[i,1] = ''
    return rtna

@xl_func(category = "Eval-Units")
@xl_arg('datrange', 'numpy_array<var>')
@xl_return('numpy_array<var>')
def py_ToSIBase(datrange):
    #datrange =np.asarray(datrange, dtype= object)
    #fvals = datrange[:,0]
    nvals = datrange.shape[0]
    
    if datrange.shape[1] > 1:
        fvals = np.asarray(datrange[:,0], dtype= np.float64)
        nunits = nvals
        if nunits > 1:
            funits = datrange[:,1]
        else:
            funit = datrange[0,1]
    else:
        fvals = np.asarray(datrange[1:,0], dtype= np.float64)
        nunits = 1
        funit = datrange[0,0]
        funit = funit.replace('.','*')
        funit = getattr(ur, funit)
        rtnunit = (1.0*funit).to_base_units().units
    rtna = np.zeros((datrange.shape[0],2), dtype= object)
    
    for i in range(0, nvals):
        if nunits > 1:
            funit = funits[i]
            
        if type(funit) == str and funit != '':
            funit = funit.replace('.','*')
            try:
                funit = getattr(ur, funit)
                rtnunit = (1.0*funit).to_base_units().units
            except:
                pass
        try:
            rtna[i,0] = float((fvals[i]*funit).to_base_units().magnitude)
        except:
            rtna[i,0] = ''

        try:
            rtna[i,1] = str(rtnunit).replace(' ** ','^')
        except:
            rtna[i,1] = ''
    return rtna

    
@xl_func(category = "Eval-Units")
@xl_arg('datrange', 'numpy_array<var>')
def py_ToSIBaseTab(datrange):
    #datrange =np.asarray(datrange, dtype= object)
    ncols = datrange.shape[1]
    nvals = datrange.shape[0]
    
    rtna = np.zeros((nvals, ncols), dtype= object)
    
    
    for i in range(0, ncols):
        funit = datrange[0,i]
        funit = funit.replace('.','*')
        try:
            funit = getattr(ur, funit)
            rtnunit = (1.0*funit).to_base_units().units
        except:
            pass
        try:
            rtna[0,i] = str(rtnunit).replace(' ** ','^') 
        except:
            rtna[0,i] = ''    
        for j in range(1, nvals):
            try:
                if datrange[j,i] != 0:
                    rtna[j,i] = float((datrange[j,i]*funit).to_base_units().magnitude)
                else:
                    rtna[j,i] = 0
            except:
                rtna[j,i] = 0
    return rtna

    
@xl_func(category = "Eval-Units")
@xl_arg('datrange', 'numpy_array<var>')
@xl_arg('rtnunits', 'numpy_array<str>', ndim=1)
def py_FromSIBase(datrange, rtnunits):
    #datrange =np.asarray(datrange, dtype= object)
    fvals = datrange[:,0]
    nvals = datrange.shape[0]
    if rtnunits.shape[0] > 1:
        fvals = np.asarray(datrange[:,0], dtype= np.float64)
        nunits = nvals
    else:
        fvals = np.asarray(datrange[1:,0], dtype= np.float64)
        nunits = 1
        rtnunit = rtnunits[0]
        rtnunit = rtnunit.replace('.','*')
        rtnunit = getattr(ur, rtnunit)
        funit = (1.0*rtnunit).to_base_units().units
    rtna = np.zeros((datrange.shape[0],2), dtype= object)
    

    for i in range(0, nvals):
        if nunits > 1:
            rtnunit = rtnunits[i]
            
            if rtnunit != '':
                rtnunit = rtnunit.replace('.','*')
                             
                try:
                    rtnunit = getattr(ur, rtnunit)
                    
                except:
                    pass
        funit = (1.0*rtnunit).to_base_units().units
                
        try:
            rtna[i,0] = float((fvals[i]*funit).to(rtnunit).magnitude)
        except:
            rtna[i,0] = ''

        try:
            rtna[i,1] = str(rtnunit).replace(' ** ','^')
        except:
            rtna[i,1] = ''
    return rtna

    
@xl_func(category = "Eval-Units")
@xl_arg('datrange', 'numpy_array<var>')
@xl_arg('rtnunits', 'numpy_array<str>', ndim=1)
def py_FromSIBaseTab(datrange, rtnunits):
    #datrange =np.asarray(datrange, dtype= object)
    ncols = datrange.shape[1]
    nvals = datrange.shape[0]
    
    rtna = np.zeros((nvals-1,ncols), dtype= object)
    
    
    for i in range(0, ncols):
        funit = datrange[0,i]
        if funit != '':
            funit = funit.replace('.','*')
            rtnunit = rtnunits[i]
            try:
                rtnunit = rtnunit.replace('.','*')
            except:
                funit = ''
            try:
                rtnunit = getattr(ur, rtnunit)
                funit = getattr(ur, funit)
            except:
                funit = ''

            for j in range(1, nvals):
                try:
                    rtna[j-1,i] = float((datrange[j,i]*funit).to(rtnunit).magnitude)
                except:
                    rtna[j-1,i] = ''
    return rtna
    
@xl_func(category = "Eval-Units")
@xl_arg('fromrange', 'numpy_array<var>')
@xl_arg('tounits', 'numpy_array<str>', ndim=1)
def py_ConvertTab(fromrange, tounits):
    #fromrange =np.asarray(fromrange, dtype= object)
    ncols = fromrange.shape[1]
    nvals = tounits.shape[0]
    
    rtna = np.zeros((nvals,ncols), dtype= object)
    for unt in tounits:
        unt = getattr(ur, unt)
    
    
    for i in range(0, ncols):
        funit = fromrange[0,i]
        funit = funit.replace('.','*')
        funit =  getattr(ur, funit)
        fval = fromrange[1,i] * funit
        
        for j in range(0, nvals):
            rtna[j,i] = float(fval.to(tounits[j]).magnitude)
    return rtna
  
@xl_func(category = "Eval-Units")
def list_units(usystem):
    rtn = getattr(ur.sys, usystem)  # getattr(su, usystem) #
    rtna = dir(rtn)
    return rtna




@xl_func(category = "Eval-Units")
@xl_arg('FtinRange', 'numpy_array<str>', ndim=1)
def py_SumFtinf(FtinRange, Denom = 0):
    """
FtInVal As Range, DecSum As Double
    """
    DecSum = 0.0
    for FtinVal in FtinRange:
        DecVal = py_FtInf2m(FtinVal)
        #return FtinVal
        DecSum = DecSum + DecVal

    return py_M2Ftinf(DecSum, Denom)

    


@xl_func(category = "Eval-Units")
@xl_arg('Denom', 'int')
@xl_arg('InDP', 'int')
def py_M2Ftinf(Mval, Denom = 0, InDP = 2):
    """
Dim ft As Double, inch1 As Double, inch2 As Double, Frac As Long, Rtn As String
'Converts MVal to ft and inches, returning a string
'If Denom is > 0 then inches are returned as a fraction with the specified denominator
' If Denom is zero or blank inches are returned as a decimal with InDP decimal places, default 2
    """
    inch1 = Mval * m2in
    
    ft = int(inch1 / 12)
    inch2 = inch1 - ft * 12
    
    if Denom > 0:
        Frac = round((inch2 - int(inch2)) * Denom, 0)
        inch2 = int(inch2)
        if Frac == Denom:
            Frac = 0
            inch2 = inch2 + 1
    else:
        inch2 = round(inch2, InDP)
        
    Rtn = str(ft) + "' " + str(inch2)
    if Denom > 0 :
        if Frac > 0 :
            Rtn = Rtn + " " + str(int(Frac)) + "/" + str(Denom) + '"'
        else:
            Rtn = Rtn + '"'
    else:
        Rtn = Rtn + '"'

    return Rtn

@xl_func(category = "Eval-Units") 
@xl_arg('Denom', 'int')
@xl_arg('InDP', 'int')
def py_M2inf(Mval, Denom = 0, InDP = 2):
    """
Dim ft As Double, inch1 As Double, Frac As Long, Rtn As String
'Converts MVal to inches, returning a string
'If Denom is > 0 then inches are returned as a fraction with the specified denominator
' If Denom is zero or blank inches are returned as a decimal with InDP decimal places, default 2
    """
    inch1 = Mval * m2in
    
    if Denom > 0:
        Frac = round((inch1 - int(inch1)) * Denom, 0)
        inch1 = int(inch1)
        if Frac == Denom:
            Frac = 0
            inch1 = inch1 + 1
    else:
        inch1 = round(inch1, InDP)

    Rtn = str(inch1)
    if Denom > 0:
        if Frac > 0:
            Rtn = Rtn + " " + str(int(Frac)) + "/" + str(Denom) + '"'
        else:
            Rtn = Rtn + '"'
    else:
        Rtn = Rtn + '"'

    return Rtn

@xl_func(category = "Eval-Units")
def py_Inf2m(Infstring):
    """
Dim inch1 As Double, Frac As Long, Rtn As String, Stringlen As Long, Spaceoff As Long, Fracoff As Long, Denom As Long
'Converts Infstring to metres, returning a double.  Infstring must be a string fraction or decimal value, terminating in "
    """
    if Infstring[-1] != '"':
        return "Input string is not in Inf format"
    
    Stringlen = len(Infstring)
    Spaceoff = Infstring.find(" ")
    if Spaceoff == -1:
        return float(Fraction(Infstring[0:Stringlen-1])) * in2m
    
    Fracoff = Infstring.find("/")
    inch1 = int(Infstring[0:Spaceoff])

    Frac = float(Infstring[Spaceoff: Fracoff])
    Denom = float(Infstring[Fracoff + 1: Stringlen-1])
    return (inch1 + Frac / Denom) * in2m

@xl_func(category = "Eval-Units")
def py_FtInf2m(FtInfstring):
    """
Dim inch1 As Double, inch2 As Double, ft As Double, Frac As Long, Infstring As String
Dim Stringlen As Long, FtOff As Long, Spaceoff1 As Long, Fracoff As Long, m As Double
'Converts FtInfstring to metres, returning a double.  FtInfstring must be a string fraction or decimal value, terminating in "
    """
    
    if FtInfstring[-1] != '"':
        return "Input string is not in FtInf format"
    
    Stringlen = len(FtInfstring)
    FtOff = FtInfstring.find("'")
    if FtOff == -1:
        return py_Inf2m(FtInfstring)
    
    m = float(FtInfstring[0:FtOff]) * 12 * in2m

    if Stringlen - FtOff - 2 < 2:
        return m
    else:
        Infstring = FtInfstring[FtOff+2:]
        return m + py_Inf2m(Infstring)

    
#@xl_func
#@xl_arg('datrange', np.array, dtype = object, ndim=2)
#@xl_arg('rtnunit', empty = '')
#@xl_arg('adddat', np.array, dtype = object, ndim=2)
#@xl_arg('out', numbers = int, empty = 0)
def Solveu(lhs, rhs, datrange, var_sym = 'x', rtnunit = '', out = 0, adddat = []):

    syms  = datrange[:,0]
    fvals = datrange[:,1]
    funits = datrange[:,2]

    if len(adddat) != 0:
        syms = np.concatenate((syms, adddat[:,0]))
        fvals = np.concatenate((fvals, adddat[:,1]))
        funits = np.concatenate((funits, adddat[:,2]))
    
    # Convert ^ to **, . to *, and remove leading =
    try:    
        lhs = exp_py(lhs)
        rhs = exp_py(rhs)
    except:
        pass
    
    rtnunit = exp_py(rtnunit)
    i=0
    for funit in funits:
        if type(funit) == str and funit != '':
            funit = funit.replace('.','')
            funitv = getattr(ur, funit)
            fval = fvals[i]*funitv
            fval = fval.to_base_units()
            try:
                fvals[i] = fval.magnitude
            except:
                pass
        i=i+1
         
    valdict = dict(zip(syms, fvals))
    
    lhs = S(lhs)
  
    rhs = S(rhs)
         
    try:
        lhs =lhs.subs(valdict)
    except:
        pass
    try:
        rhs =rhs.subs(valdict)
    except:
        pass 

    x =symbols(var_sym)
    eq = Eq(lhs,rhs)
    res = (solve(eq, x))

    rtn =np.zeros((np.shape(res)[0],2))
    if rtnunit != '':    
        rtnunit = rtnunit.replace('.','*')
        rtnunit = getattr(ur, rtnunit)
        rtnfact = 1.0*rtnunit
        rtnfact = rtnfact.to_base_units().magnitude

    i = 0
    for val in res:
        try:
            rtn[i,0] = float(val)/rtnfact
        except:
            cval = complex(val)/rtnfact
            rtn[i,0] = cval.real
            rtn[i,1] = cval.imag
        i= i+1
        
    if out >0:
        return rtn[out-1,:]
    else:
        return rtn 



#@xl_func
# def xlw_mypp(plen, lunit = 'm', g = spc.g, gunit = 'm/s**2'):
#     lunit = getattr(ur, lunit)
#     gunit = getattr(ur, gunit)
#     plen = plen*lunit
#     g = g * gunit #spc.g*ur.m/(ur.s**2)
#     rtn = mypp(plen, g)
#     return rtn.magnitude, str(rtn.units)

# @ur.wraps(ur.second, (ur.meter, ur.m/(ur.s**2)))    
# def mypp(plen, g):
#     return pend_period(plen, g)

    
# def pend_period(plen, g):
#     return 2*np.pi*(plen/g)**0.5
    
# mpmath functions

@xl_func
@xl_arg('dp', 'int')
def mp_setdp(dp = 15):
    mp.dps = dp
    return mp.dps
    
@xl_func
def mp_sin(x):
    return str(mp.sin(x))
    
@xl_func
def mp_cos(x):
    return str(mp.cos(x))
    
@xl_func
@xl_arg('syms', 'numpy_array<str>', ndim=1)
@xl_arg('vals', 'str[]') #numpy_array<var>', ndim = 1)
def mp_Eval(func, syms = [], vals = [], returnstring = True):
    """
Evaluate a fuction passed as a string

:param func: Function to evaluate
:param syms: Function parameter list; single row or column
:param vals: Parameter values, single row or column
:param returnstring: Return result as a string if True (default), or a float if false 
    """
    func = exp_py(func)
    f = eval('lambda ' + ', '.join(syms) +': ' + func )
    if len(vals) != 0:
        vals =np.asarray(vals, dtype= object)
        for i in range(0, vals.shape[0]): 
            if returnstring:                
                vals[i] =  mp.mpf(vals[i])
            else:
                vals[i] =  fp.mpf(vals[i])
        #for val in vals: val = mp.mpf(val)
    if returnstring:
        res =  f(*vals) # mpmathify(f)
        return str(res)
    else:
        return f(*vals)

@xl_func
@xl_arg('syms', 'numpy_array<str>', ndim=1)
@xl_arg('vals', 'str[]') #numpy_array<var>', ndim = 1)
def mp_(func, syms = [], vals = []):
    """
Shortcut for mp_Eval function to evaluate a fuction passed as a string, returns value as float

:param func: Function to evaluate
:param syms: Function parameter list; single row or column
:param vals: Parameter values, single row or column
    """
    res = mp_Eval(func, syms, vals, False)
    try:
        return eval(res)
    except:
        return res

def testfun(x):
    return [x[0] + 0.5 * (x[0] - x[1])**3 - 1.0, 0.5 * (x[1] - x[0])**3 + x[1]]

@xl_func
@xl_arg('func', 'str')
@xl_arg('limits', 'float[]') #numpy_array<var>', ndim = 1)
def mp_Quadts(func, limits):
    """
Evaluate integral of a fuction passed as a string

:param func: Function to evaluate
:param limits: Integration limits; single row or column
    """
    # quad(lambda x: 2/(x**2+1), [0, inf])
    lfunc = eval('lambda x: ' + func)
    return str(mp.quadts(lfunc, limits))

@xl_func
@xl_arg('val', 'numpy_array<var>', ndim=1)
@xl_arg('convertto', 'str')
@xl_arg('out', 'int')
def py_Quant(val, convertto = None, out = 0):
    unit = val[1]
    # Convert ^ to **, and remove leading =
    unit = exp_py(unit)

    quan = val[0]*ur(val[1])
    if convertto != None:
        convertto = exp_py(convertto)
        quan = quan.to(convertto)
    
    if out == 0:
        if convertto != None:
           res = [quan.magnitude] 
        else:
            res = [[quan.magnitude, str(quan.units)]]
        return res
    else:
        res = [[quan.magnitude, str(quan.units), str(quan.dimensionality)]]
        if out < 3:
            return res[0][out]
        else:
            return res



def func1(x, vals):
    return np.exp(x) * np.sin( vals*x)