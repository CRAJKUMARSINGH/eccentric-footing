#-------------------------------------------------------------------------------
# Name:         pySciPy3
# Purpose:      Call Scipy functions from  Excel
#
# Author:      Doug Jenkins
#
# Created:     15/11/2026
# Copyright:   (c) Interactive Design Services Pty Ltd 2014-2026
# Licence:     GNU General Public Licence
#-------------------------------------------------------------------------------

from __future__ import division
import sys
import copy
import numpy  as np
import scipy  as sp
from math import log, exp, sin, cos, tan, sqrt, fsum
import math
import ast
try:

    from inspect import currentframe, getmembers, isfunction, getdoc, signature, getargvalues, getfullargspec, signature
    import threading
    # from numba import jit, njit, prange, set_num_threads, get_num_threads
    # from numba.core.extending import register_jitable
except:
    xlcAlert('Scipy not imported-1')
    
import scipy.fftpack as ff
import scipy.integrate as squad
import scipy.optimize as sopt
import scipy.interpolate as sint
import scipy.special as special
import scipy.constants
import scipy.stats as st
import scipy.signal as sig
import importlib as imp

# from sympy import symbols, parsing, latex, Integral  
# from sympy.parsing.latex import parse_latex
from py_Units4Excel import py_Eval
 
try:
    import PythonSpaceFuncs3
except ImportError:
    pass 
    
from scipy.sparse import spdiags, kron
from scipy.sparse.linalg import spilu, LinearOperator

import matplotlib.pyplot as plt
from matplotlib import style

import pandas as pd

from pyxll import xl_func, xl_arg, xl_return
from pyxll import xl_menu, get_active_object, xl_app, xl_macro, plot

import win32com.client
import win32api

import time

@xl_func
@xl_arg('datrange', 'dataframe<index = False>')  
@xl_return('dataframe')
def getdframe(datrange):
    return datrange


@xl_func
@xl_arg('datrange', 'series<index = False>')    
@xl_return('series<index = False>')
def getdseries(datrange):
    return datrange

def exp_py(str):
    str = str.replace('^', '**')
    str = str.replace('=', '')
    return str

def getkwargs(args):
    kwargs = {}
    if sys.version_info < (3, 0):
        for i in range(1, int(args[0])+1,2):
            if type(args[i+1]) == unicode:
                kwargs[args[i]] = str(args[i+1])
            else:
                kwargs[args[i]] = (args[i+1])
    else:
        for i in range(1, int(args[0])+1,2):
            kwargs[args[i]] = (args[i+1])
    return kwargs

@xl_func
@xl_arg('kwargs', 'dict<str, var>')
@xl_return('dict<str, var>')
def get_kwargs_int_range(kwargs, reduce = True):
    for  key in kwargs:
        if type(kwargs[key]) == float:
            try:
                if kwargs[key] - int(kwargs[key]) == 0 : kwargs[key] = int(kwargs[key])
            except:
                pass
        elif type(kwargs[key]) == str:
            try:
                kwargs[key] = np.array(xl_app().Range(kwargs[key]).Value, dtype = object)
                if reduce:
                    if kwargs[key].ndim > 1:
                        if kwargs[key].shape[0] == 1:
                            kwargs[key] = kwargs[key][0,:] #np.array(kwargs[key][0,:])
                        elif kwargs[key].shape[1] == 1:
                            kwargs[key] = kwargs[key][:,0] #np.array(kwargs[key][:,0])
            except:
                pass
    return kwargs

# @xl_func
# @xl_arg('rngaddr', 'str')
# @xl_return('obj')
# def get_range(rngaddr):
#     rngval = np.array(xl_app().Range(rngaddr).Value)
#     return rngval

# @xl_func
# @xl_arg('rng', 'numpy_array')
# @xl_return('obj')
# def get_rangevals(rng):
#     return rng
        

def getintkwargs(kwargs):
    for  key in kwargs:
        if type(kwargs[key]) == float:
            try:
                if kwargs[key] - int(kwargs[key]) == 0 : kwargs[key] = int(kwargs[key])
            except:
                pass
    return kwargs
    
# def getkwargs(args):
    # kwargs = {}
    # for i in range(1, int(args[0])+1,2):
        # if type(args[i+1]) == unicode:
            # kwargs[args[i]] = str(args[i+1])
        # else:
            # kwargs[args[i]] = (args[i+1])
    # return kwargs

##@xl_func
#@xl_arg('drange', dict)
def Array2Dict(drange):
    return drange

@xl_func
@xl_arg('firstarg', 'int')
@xl_arg('numargs', 'int')
@xl_return('numpy_column<var>')
def get_soptargs(afunc, firstarg, numargs):
    afun = getattr(sopt, afunc)
    argnames = afun.__code__.co_varnames
    if numargs == 0: numargs = afun.__code__.co_argcount
    return np.array(argnames[firstarg: numargs])


def getargs(arga):
    rtnargs = []
    for a in arga:
        if a != None:
            if int(a) - a == 0:a=int(a)
            rtnargs.append(a)
    return rtnargs

def getargs2(arga, nrows=0):
    rtnargs = []
    if nrows == 0: nrows = arga.shape[0]
    for i in range(0, nrows):
        rtna = []
        for a in arga[i]:
            if np.isnan(a) == False:
                if int(a) - a == 0:a=int(a)
                rtna.append(a)
        if len(rtna) == 1: rtna = rtna[0]
        rtnargs.append(rtna)
    return rtnargs


    
@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.curve_fit.html!0")
@xl_arg('func','str')
@xl_arg('x', 'numpy_array', ndim = 1)
@xl_arg('y', 'numpy_array', ndim = 1)
@xl_arg('p0', 'numpy_array', ndim = 1)
@xl_arg('kwargs', 'dict')
@xl_return('numpy_array', ndim=2)
def py_Curve_fit(func, x, y, p0, sigma = None, absolute_sigma = None, check_finite = None, bounds = None, method= None, kwargs = None):
    """
Use non-linear least squares to fit a function, f, to data.

:param func: The model function
:param x:     The independent variable where the data is measured.
:param y:     The dependent data --- nominally f(xdata, ...)
:param p0:     Initial guess for the parameters.  If None, then the initial values will all be 1.
:param sigma = None:     Determines the uncertainty in `ydata`. 
:param absolute_sigma = None:     If True, `sigma` is used in an absolute sense and the estimated parameter covariance `pcov` reflects these absolute values.
:param check_finite = None:     If True, check that the input arrays do not contain nans or infs,
:param bounds = None:     Lower and upper bounds on parameters. Defaults to no bounds.
:param method= None:     Method to use for optimization.  See `least_squares` for more details.
:param kwargs = None: Other keyword arguments; see manual for details
"""

    stime = time.perf_counter()
    try:
        fun = globals()[func]
    except:
        try:
            fun = eval(func)
        except:
            return "Invalid function"

    if bounds == None : bounds = [-np.inf, np.inf]
    if kwargs == None:
        res = sopt.curve_fit(fun, x, y, p0, sigma, absolute_sigma, check_finite, bounds, method)
    else:
        res = sopt.curve_fit(fun, x, y, p0, sigma, absolute_sigma,check_finite, bounds, method, **kwargs)
    nres = res[0].shape[0]
    resa = np.zeros((nres, nres+1))
    resa[:,0] = res[0]
    resa[:,1:] =res[1]
    return resa

@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.curve_fit.html!0")
@xl_arg('func','str')
@xl_arg('x', 'numpy_array', ndim = 1)
@xl_arg('y', 'numpy_array', ndim = 1)
@xl_arg('p0', 'numpy_array', ndim = 1)
@xl_arg('kwargs', 'dict<str, var>')
#@xl_return('numpy_array', ndim=2)
def py_Curve_fitD(func, x, y, p0, kwargs = None):
    # stime = time.perf_counter()
    """
Use non-linear least squares to fit a function, f, to data. Optional arguments passed as dictionary.

:param func: The model function
:param x:     The independent variable where the data is measured.
:param y:     The dependent data --- nominally f(xdata, ...)
:param p0:     Initial guess for the parameters.  If None, then the initial values will all be 1..
:param kwargs: Other  keyword arguments; see manual for details
"""

    try:
        fun = globals()[func]
    except:
        try:
            fun = eval(func)
        except:
            return "Invalid function"

    if kwargs == None:
        res = sopt.curve_fit(fun, x, y, p0)
    else:
        kwargs = get_kwargs_int_range(kwargs)
        #  return kwargs['bounds']
        res = sopt.curve_fit(fun, x, y, p0, **kwargs)
    nres = res[0].shape[0]
    resa = np.zeros((nres, nres+1))
    resa[:,0] = res[0]
    resa[:,1:] =res[1]
    return resa

    
# @xl_func(category = "Scipy")
# @xl_arg('Obj', 'object')
# @xl_arg('start','int')
# @xl_arg('end','int')
# @xl_arg('asrow', 'bool')
# @xl_return('numpy_array<var>', ndim = 2)   
# def py_RtnRows(Obj, start=0, end = 0, asrow = True):
#     """
# Return a range of rows from a cache object
#     """
#     if end < start + 1: end = start+1
#     rtntype = type(Obj[start])

#     if rtntype == tuple:
#         return np.array(Obj[start:end])
#     elif rtntype== np.ndarray:        
#         return Obj[start:end]
#     else:    
#         return np.array(Obj[start:end])

# @xl_func(category = "Scipy")
# @xl_arg('Obj', 'object')
# @xl_arg('start','int')
# @xl_arg('end','int')
# @xl_arg('asrow', 'bool')
# @xl_return('numpy_array', ndim = 2)   
# def py_RtnRowsC(Obj, start=0, end = 0, asrow = True):
#     """
# Return a range of rows from a complex number cache object
#     """
#     if end < start + 1: end = start+1
#     rtntype = type(Obj[start])
    
#     return np.str(Obj)

    # if rtntype == tuple:
        # rtn = np.array(Obj[start:end])
    # elif rtntype== np.ndarray:        
        # rtn = Obj[start:end]
    # else:    
        # rtn = np.array(Obj[start:end])
    # for val in rtn:
        # val = str(val)
        
# @xl_func(category = "Scipy")
# @xl_arg('Obj', 'object')
# @xl_arg('row','int')
# @xl_arg('asrow', 'bool')
# @xl_return('numpy_row')   
# def py_RtnRow(Obj, row):
#     """
#     Return a specified row from a cache object
#     """
#     rtntype = type(Obj[row])
#     if rtntype== np.ndarray:        
#         return Obj[row]
#     else:
#         if rtntype == tuple:
#             return np.array(Obj[row])
#         else:    
#             return np.array([Obj[row]])

# @xl_func(category = "Scipy")
# @xl_arg('dict', 'dict')
# @xl_arg('key','str')
# @xl_return('var')   
# def py_RtnItem(dict, key):
#     """
#     Return a specified item from a cached dictionary
#     """
#     rtntype = type(dict[key])
#     if rtntype== np.ndarray:        
#         return dict[key]
#     else:
#         if rtntype == tuple:
#             return dict[key]
#         else:    
#             return [dict[key]]

        
# @xl_func(category = "Scipy")
# @xl_arg('Obj', 'object')
# @xl_return('str')   
# def py_RtnObjType(Obj):
#     """
#     Return the type of a cache object
#     """
#     return str(type(Obj))

    
@xl_func(category = "Pandas", help_topic="https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.corr.html!0")
@xl_arg('x', 'dataframe<index=0, columns=0>')
@xl_return('dataframe<columns=False>')    
def py_Correl(x):
    return x.corr()
        
    
@xl_func(category = "Pandas", help_topic="https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.describe.html#pandas.DataFrame.describe!0")
@xl_arg('x', 'dataframe<index=0, columns=0>')
@xl_return('dataframe<columns=False>')    
def py_PStats(x, stat):
    method = getattr(x, stat)
    return method()
       
@xl_func(category = "Pandas", help_topic="https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.describe.html#pandas.DataFrame.describe!0")
@xl_arg('x', 'dataframe')
@xl_arg('ax', 'int')
@xl_return('series<index=False>')    
def py_PStats2(x, stat, ax = 0):
    method = getattr(x, stat)
    return method(ax)

    
#@xl_arg('x', 'list', dims=2)
def list_function_2d(x):
    xstr = str(x)
    return xstr


@xl_func
@xl_arg('param', 'numpy_array<str>', ndim=1)
@xl_arg('vals', 'numpy_array', ndim=1)
@xl_arg('var_', 'str')
def Evalforx(xval, sfunc, param = [], vals = [], var_ = 'x', out = 1):
    if out == 1:
        if len(param) > 0:
            param = np.insert(param, 0, var_)
            vals = np.insert(vals, 0, xval)
            return py_Eval(sfunc, param, vals)
        else:
            return py_Eval(sfunc, [var_], [xval])
    else:
        return py_Eval(sfunc, param, vals, -1)
    
@xl_func
@xl_arg('param', 'numpy_array<str>', ndim=1)
@xl_arg('vals', 'numpy_array', ndim=1)
def Evalforxy(y, x, sfunc, param = [], vals = []):
    var_ = np.array(['y','x'])
    yxvals = np.array([y,x])
    if len(param) > 0:
        param = np.insert(param, 0, var_)
        vals = np.insert(vals, 0, yxvals)
        return py_Eval(sfunc, param, vals)
    else:
        return py_Eval(sfunc, var_, yxvals)

@xl_func
def Evalforxyz(z, y, x, sfunc, param = [], vals = []):
    var_ = np.array(['z','y','x'])
    zyxvals = np.array([z,y,x])
    if len(param) > 0:
        param = np.insert(param, 0, var_)
        vals = np.insert(vals, 0, zyxvals)
        return py_Eval(sfunc, param, vals)
    else:
        return py_Eval(sfunc, var_, zyxvals)

    

# Integration Functions

@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.quad.html!0")
@xl_arg('IntA', 'numpy_array', ndim=1)
def py_intEC2(IntA):
    """Integrate xl_EC2SB_parablin function"""
    xepscu2 = IntA[2]

    force = squad.quad(EC2SB_parablin, 0, xepscu2, args = (IntA)) #fcd, xeps2, xepscu2, n, w, k))
    return force

def EC2SB_parablin(x, vals):
# return stress at x from the NA for EC 2 parabolic-linear stress block
    fcd = vals[0]
    xeps2 = vals[1]
    xepscu2 = vals[2]
    n = vals[3]
    w = vals[4]
    k = vals[5]
    if x > xeps2:
        stress = fcd
    elif x > xepscu2:
        return 0
    else:
        stress = fcd*(1 - (1-x/xeps2)**n)
    force = stress * (w+k*x)
    mom = force * x
    return force

@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.quad.html!0")
@xl_arg('func','str')
@xl_arg('limits', 'numpy_array', ndim = 1)
@xl_arg('paramlist', 'numpy_array<str>', ndim = 1)
@xl_arg('vals', 'numpy_array', ndim = 1)
@xl_arg('var', 'str')
@xl_arg('kwargs', 'dict')
@xl_return('numpy_array', ndim=2)
def py_QuadS(func, limits, paramlist = [], vals = [], var = 'x', kwargs = {}):
    """
Integrate the function specified in the string 'func' with respect to var

:param func: Function to be integrated
:param limits: Integration limits, single roworcolumn
:param paramlist = []: Fixed function parameters, single column or row
:param vals = []: Parameter values, single column or row
:param var = x: Integration variable
:param kwargs = {}: Addittional keyword arguments.  See Scipy help for details
    """
    stime = time.perf_counter()
    func = exp_py(func) 
    start = limits[0]
    stop = limits[1]
    try:
        kwargs['limit'] = int(kwargs['limit'])
    except:
        pass
    intsym = '∫'
    if intsym in func: func = func.replace(intsym, '')
    if len(paramlist) > 0: func = py_Eval(func, paramlist, vals, -1)
    
    res, err = squad.quad(Evalforx, start, stop, args = (func, [], [], var), **kwargs) 
    return np.array([[res, err, time.perf_counter()-stime]])


def xeqy(x):
    return x    
    
@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.dblquad.html!0")
@xl_arg('func','str')
@xl_arg('limits', 'numpy_array<var>', ndim = 1)
@xl_arg('limits2', 'numpy_array<var>', ndim = 1)
@xl_arg('paramlist', 'numpy_array<str>', ndim = 1)
@xl_arg('vals', 'numpy_array',ndim =1)
@xl_arg('kwargs', 'dict')
@xl_return('numpy_array', ndim=2)
def py_DblQuadS(func, limits, limits2, paramlist = [], vals = [], kwargs = {}):
    """
Double Integrate the function specified in the string 'func' with respect to x and y

:param func: Function to be integrated
:param limits: Integration limits, single roworcolumn
:param paramlist = []: Fixed function parameters, single column or row
:param vals = []: Parameter values, single column or row
:param kwargs = {}: Addittional keyword arguments.  See Scipy help for details
    """
    stime = time.perf_counter()
    func = exp_py(func) 
    start = limits[0]
    if type(start) == str:
        try:
            start = eval(start)
        except:
            pass
    stop = limits[1]
    if type(stop) == str:
        try:
            stop = eval(stop)
        except:
            pass
    gfun = limits2[0]
    hfun  = limits2[1]
    gtype = type(gfun)
    if type(gfun)  == str:
        gfun = exp_py(gfun)
        gfun = eval('lambda x: ' + gfun )
    if type(hfun)  == str:
        hfun = exp_py(hfun)
        hfun = eval('lambda x: ' + hfun )
    try:
        kwargs['limit'] = int(kwargs['limit'])
    except:
        pass
    res, err = squad.dblquad(Evalforxy, start, stop, gfun, hfun, args = (func, paramlist, vals), **kwargs) 
    return np.array([[res, err, time.perf_counter()-stime]])

@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.tplquad.html!0")
@xl_arg('func','str')
@xl_arg('limits', 'numpy_array', ndim = 1)
@xl_arg('limits2', 'numpy_array<var>', ndim = 1)
@xl_arg('limits3', 'numpy_array<var>', ndim = 1)
@xl_arg('paramlist', 'numpy_array<str>', ndim = 1)
@xl_arg('vals', 'numpy_array')
@xl_arg('kwargs', 'dict')
@xl_return('numpy_array', ndim=2)
def py_TplQuadS(func, limits, limits2, limits3, paramlist = [], vals = [], kwargs = {}):
    """
Triple Integrate the function specified in the string 'func' with respect to x and y

:param func: Function to be integrated
:param limits: Integration limits, single roworcolumn
:param paramlist = []: Fixed function parameters, single column or row
:param vals = []: Parameter values, single column or row
:param kwargs = {}: Addittional keyword arguments.  See Scipy help for details
    """
    stime = time.perf_counter()
    func = exp_py(func) 
    start = limits[0]
    stop = limits[1]
    gfun = limits2[0]
    hfun  = limits2[1]    
    qfun = limits3[0]
    rfun  = limits3[1]    
    
    if type(gfun)  == str:
        gfun = exp_py(gfun)
        gfun = eval('lambda x: ' + gfun )
    if type(hfun)  == str:
        hfun = exp_py(hfun)
        hfun = eval('lambda x: ' + hfun )
    if type(qfun)  == str:
        qfun = exp_py(qfun)
        qfun = eval('lambda x: ' + qfun )
    if type(rfun)  == str:
        rfun = exp_py(rfun)
        rfun = eval('lambda x, y: ' + rfun )
        
    try:
        kwargs['limit'] = int(kwargs['limit'])
    except:
        pass
    res, err = squad.tplquad(Evalforxyz, start, stop, gfun, hfun, qfun, rfun, args = (func, paramlist, vals), **kwargs) 
    return np.array([[res, err, time.perf_counter()-stime]])

@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.nquad.html!0")
@xl_arg('func','str')
@xl_arg('params', 'numpy_array<str>', ndim = 1)
@xl_arg('limits', 'var[][]')
@xl_arg('vals', 'numpy_array', ndim=1)
@xl_arg('kwargs', 'dict')
#@xl_return('numpy_array<var>', ndim=2)
def py_NQuadS(func, params, limits, vals =[], kwargs = {}):
    """
Integrate the multi-variable function specified in the string 'func'.

:param func: Function to be integrated
:param limits: Integration limits, single roworcolumn
:param paramlist = []: Fixed function parameters, single column or row
:param vals = []: Parameter values, single column or row
:param kwargs = {}: Addittional keyword arguments.  See Scipy help for details
    """
    stime = time.perf_counter()
    func = exp_py(func)
    func = 'lambda ' + ','.join(params) + ':' + func 
    func =  eval(func)    
    n = len(limits)
    nparam = params.shape[0]
    
    for i in range(0,n):
        if type(limits[i][0])  == str:
            limfun = exp_py(limits[i][0])
            paramlist = ','.join(params[i+1:nparam])  ##paramlist = ','.join(params[i+1:nparam])
            limits[i] = eval('lambda ' + paramlist + ': ' + limfun )

    try:
        kwargs['limit'] = int(kwargs['limit'])
    except:
        pass

    res, err = squad.nquad(func, limits, args = vals, opts=kwargs)    
    return np.array([[res, err, time.perf_counter()-stime]])
 

@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.nquad.html!0")
@xl_arg('func','str')
@xl_arg('params', 'numpy_array<str>', ndim = 1)
@xl_arg('limits', 'var[][]')
@xl_arg('vals', 'numpy_array', ndim=1)
@xl_arg('kwargs', 'dict')
@xl_return('numpy_array', ndim=2)
def py_NQuadF(func, params, limits, vals =[], kwargs = {}):
    """
Integrate the multi-variable function specified in the string 'func'.

:param func: Function to be integrated
:param limits: Integration limits, single roworcolumn
:param paramlist = []: Fixed function parameters, single column or row
:param vals = []: Parameter values, single column or row
:param kwargs = {}: Addittional keyword arguments.  See Scipy help for details
    """
    stime = time.perf_counter()
    func = exp_py(func)
    func =  eval(func)    
    n = len(limits)
    nparam = params.shape[0]
    
    for i in range(0,n):
        if type(limits[i][0])  == str:
            limfun = exp_py(limits[i][0])
            paramlist = ','.join(params[i+1:nparam])
            limits[i] = eval('lambda ' + paramlist + ': ' + limfun )
    
    try:
        kwargs['limit'] = int(kwargs['limit'])
    except:
        pass
    res, err = squad.nquad(func, limits, args = vals, opts=kwargs) 
    return np.array([[res, err, time.perf_counter()-stime]])

def x_bounds(y,x):
    return [0., y] 
    
def y_bounds(x):
    return [0., x]
    
def z_bounds():
    return [1., 2.]
    
@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.quad.html!0")
@xl_arg('limits', 'numpy_array', ndim = 1)
@xl_arg('vals', 'numpy_array', ndim = 1)
@xl_return('numpy_array', ndim=2)
def py_QuadFunc1(limits, vals):
    stime = time.perf_counter()
    if len(vals) == 0: vals = vals[0]
    start = limits[0]
    stop = limits[1]
    res, err  = squad.quad(func1, start, stop, args = (vals))
    return np.array([[res, err, time.perf_counter()-stime]])

    
@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.quad.html!0")
@xl_arg('func','str')
@xl_arg('limits', 'numpy_array', ndim = 1)
@xl_arg('vals', 'numpy_array',ndim = 1)
@xl_arg('kwargs', 'dict')
@xl_return('numpy_array', ndim=2)
def py_QuadF(func, limits =[], vals =[], kwargs = {}):
    """
Integrate a Python function with respect to x

:param func: Name of function to be integrated
:param limits =[]: Integration limits, single roworcolumn
:param vals =[]: Values of function fixed parameters, single column or row
:param kwargs = {}: Addittional keyword arguments.  See Scipy help for details
    """
    stime = time.perf_counter()
    start = limits[0]
    stop = limits[1]
    try:
        kwargs['limit'] = int(kwargs['limit'])
    except:
        pass
    res, err  = squad.quad(callfunc, start, stop, args = (func, vals))
    return np.array([[res, err, time.perf_counter()-stime]])
    
@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.dblquad.html!0")
@xl_arg('func','str')
@xl_arg('limits', 'numpy_array', ndim = 1)
@xl_arg('limits2', 'numpy_array<var>', ndim = 1)
@xl_arg('vals', 'numpy_array',ndim = 1)
@xl_arg('kwargs', 'dict')
@xl_return('numpy_array', ndim=2)
def py_DblQuadF(func, limits, limits2, vals =[], kwargs = {}):
    """
Integrate a Python function with respect to x

:param func: Name of function to be integrated
:param limits =[]: Integration limits, single roworcolumn
:param vals =[]: Values of function fixed parameters, single column or row
:param kwargs = {}: Addittional keyword arguments.  See Scipy help for details
    """
    stime = time.perf_counter()
    start = limits[0]
    stop = limits[1]
    gfun = limits2[0]
    hfun  = limits2[1]
    if type(gfun)  == str:
        gfun = exp_py(gfun)
        gfun = eval('lambda x: ' + gfun )
    if type(hfun)  == str:
        hfun = exp_py(hfun)
        hfun = eval('lambda x: ' + hfun )
    try:
        kwargs['limit'] = int(kwargs['limit'])
    except:
        pass
    res, err  = squad.dblquad(callfunc2, start, stop, gfun, hfun, args = (func, vals), **kwargs)
    return np.array([[res, err, time.perf_counter()-stime]])
    
@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.tplquad.html!0")
@xl_arg('func','str')
@xl_arg('limits', 'numpy_array', ndim = 1)
@xl_arg('limits2', 'numpy_array<var>', ndim = 1)
@xl_arg('limits3', 'numpy_array<var>', ndim = 1)
@xl_arg('vals', 'numpy_array',ndim = 1)
@xl_arg('kwargs', 'dict')
@xl_return('numpy_array', ndim=2)
def py_TplQuadF(func, limits, limits2, limits3, vals =[], kwargs = {}):
    """
Integrate a Python function with respect to x

:param func: Name of function to be integrated
:param limits =[]: Integration limits, single roworcolumn
:param vals =[]: Values of function fixed parameters, single column or row
:param kwargs = {}: Addittional keyword arguments.  See Scipy help for details
    """
    stime = time.perf_counter()
    start = limits[0]
    stop = limits[1]
    gfun = limits2[0]
    hfun  = limits2[1]
    qfun = limits3[0]
    rfun  = limits3[1]
    if type(gfun)  == str:
        gfun = exp_py(gfun)
        gfun = eval('lambda x: ' + gfun )
    if type(hfun)  == str:
        hfun = exp_py(hfun)
        hfun = eval('lambda x: ' + hfun )
    if type(qfun)  == str:
        qfun = exp_py(qfun)
        qfun = eval('lambda x: ' + qfun )
    if type(rfun)  == str:
        rfun = exp_py(rfun)
        rfun = eval('lambda x, y: ' + rfun )
    try:
        kwargs['limit'] = int(kwargs['limit'])
    except:
        pass
    res, err  = squad.tplquad(callfunc3, start, stop, gfun, hfun, qfun, rfun, args = (func, vals), **kwargs)
    return np.array([[res, err, time.perf_counter()-stime]])

@xl_func()
@xl_arg('func','str')
@xl_arg('Symbols', 'numpy_array<str>', ndim = 1)
@xl_arg('values', 'numpy_array', ndim = 1)
@xl_arg('Parms', 'numpy_array<var>', ndim = 1)
@xl_arg('evaltype', 'int')
@xl_return('numpy_array<var>', ndim=2)
def py_QUAD_TS(func, Parms, Symbols = [], values = [], evaltype = 1):
    """
Integrate a function string or Python function using Tanh-Sinh quadrature

:param func: Name of function to be integrated
:param Parms: Integration variable, Lower limit, Upper limit, Tolerance = 1E-8, Max levels = 10;  single row or column
:param Symbols =[]: Equation constant symbols
:param values =[]: Values of function fixed parameters, single column or row
:param evaltype = 1: 1 = Spreadsheet string, 2 = Python function
    """
# This function and documentation are based on Excel VBA code by Graham Dennes.  Free download at https://newtonexcelbach.com/2021/11/22/tanh-sinh-quadrature-v-5-3/
    # ' Do some parameter checks.
    # ' Prepare Result() array for possible error exit
    resA = np.empty(1, object)

    # ' Check the fourth input cell range for min. amd max. parameter count
    Parmscount = Parms.shape[0]

    # ' If not correct parameters count, exit with message
    if Parmscount < 3 : #             ' 3 parameters required
        resA[0] = ' ERROR: 3 params. reqd '
        return resA


    if func == "":
        resA[0] = ' ERROR: No integrand! '
        return resA

    if Parms[0] == "":
        resA[0] = '  ERROR: No variable! '
        return resA
    
    if type(Parms[1]) != float or type(Parms[2]) != float:
        resA[0] = ' ERROR: One or both limits missing! '
        return resA

    # ' Ensure the upper limit is greater than the lower limit
    if Parms[2] < Parms[1] :
        resA[0] = ' ERROR: Check limit values '
        return resA

    # ' Ensure the variable occurs at least once in the function!
    if evaltype == 1:
        if func.find(Parms[0]) == -1 :         # if not found then exit with message
            resA[0] = 'Variable not in Function'
            return resA
     
    resA = np.zeros((1,4))
    # ' Get the two limits of integration and the integrating variable:
    a = Parms[1]    #' lower limit
    b = Parms[2]    #' upper limit
    c = [Parms[0]]    #' intvar
    if evaltype == 1 :
        numvals = len(values)
        if numvals > 0:
            c = np.insert(Symbols, 0, Parms[0]) 
            values = np.insert(values, 0, 0.)
        else:
            values = np.array([0.])

    # ' Get timer count
    resA[0,2] = time.perf_counter()
    
    # ' Set some program constants. These are the optimum values.
    # ' epsilon
    eps = 10 **-15  #                 # ' eps = 10^-15 is OPTIMUM!
    # ' convergence tolerance
    if Parmscount > 3:
        TOL = Parms[3]
    else:
        TOL = 10**-7   #                 ' tol = 10^-7 is OPTIMUM!
    # ' max level
    maxlevel  = 0
    if Parmscount > 4:
        try:
            maxlevel = int(Parms[4])
        except:
            maxlevel = 10
    if maxlevel == 0:   maxlevel = 10 
    
    bma2 = (b - a) / 2   #' interval half-length
    bpa2 = (b + a) / 2   #' centre of interval

    k = 0                #' level counter
    if evaltype == 1:
        values[0] = bpa2
        ss = py_Eval(func, c, values, evaltype)  
    else:
        ss = callfunc(bpa2, func, values)
    evals = 1

    errval = 1.
    p = 1.
    sslast = 0.
    while errval >= TOL and k <= maxlevel:
        ssp = 0
        J = 1
        h = 2 ** -k
               
        while abs(p) > abs(ssp * eps):
            t = h * J
            expt = exp(t)
            u = exp(1 / expt - expt)   # ' = exp(-(expt - 1/expt)) = exp(-2 (expt -1/expt) /2) = exp(-2 sinh t)
            r = 2 * u / (1 + u)        # '  r = 1 - tanh(sinh t)

# '           Added so as to check that r <> 0 and r <> 1 to ensure r hasn't rounded to 0 or 1 when tanh(sinh(t)) is very close to 0 or 1.
            if r != 0 and r != 1: 
                x = bma2 * r
            else: 
                break 

# '           Added to check that (a + x) > a to ensure (a + x) hasn't rounded to a when x is very small.
# '           This prevents calculation of the function at lower limit a.

            if (a + x) > a :
                if evaltype == 1:
                    values[0] = a + x
                    fp = py_Eval(func, c, values, evaltype)
                else:
                    fp = callfunc((a + x), func, values)

                evals = evals + 1
            

# '           Added to check that (b - x) < b to ensure (b - x) hasn't rounded to b when x is very small.
# '           This prevents calculation of the function at upper limit b.

            if (b - x) < b :
                if evaltype == 1:
                    values[0] = b - x
                    fm = py_Eval(func, c, values, evaltype) 
                else:
                    fm = callfunc((b - x), func, values)
                
                evals = evals + 1
        

            w = (expt + 1 / expt) * r / (1 + u)   # ' w = cosh t / cosh^2 (sinh t)     See separate proof.
            
            p = (fp + fm) * w
            ssp = ssp + p
            if k > 0: 
                J = J + 2 
            else: 
                J = J + 1
    
        ss = ss + ssp
        errval = abs(2 * sslast / ss - 1)
        sslast = ss
        k = k + 1
    
    resA[0,0] = ss * bma2 * h             # ' load the integral result,
    resA[0,1] = errval                    # ' its error value,
    resA[0,3] = evals                     # ' func evals
    resA[0, 2] = time.perf_counter() - resA[0, 2]    # ' and the calculation time

    return resA       # ' Return the results as an array.




# Requires licenced copy of Sigma
# @xl_func()
# @xl_arg('func','str')
# @xl_arg('limits', 'numpy_array', ndim = 1)
# @xl_arg('ftype', 'int')
# @xl_return('numpy_array', ndim=2)
# def Quad_TS(Func, limits, ftype, lenaw, var):
#     res = np.zeros(6)
#     stime = time.perf_counter()
#     x = np.zeros(3)
#     a = limits[0]
#     b = limits[1]
 
#     val, error_estimate = tanh_sinh.integrate(func, a, b, 1.0e-14)
#     # Optional: Specify first and second derivative for better error estimation
#     # f_derivatives={
#     #     1: lambda x: np.exp(x) * (np.cos(x) - np.sin(x)),
#     #     2: lambda x: -2 * np.exp(x) * np.sin(x),
#     # },

#     etime = time.perf_counter()
#     res[0] = val
#     res[1] = error_estimate
#     res[2] = 0
#     res[3] = etime - stime2
#     res[4] = etime - stime    
#     return res
 
# def Quad_TSi(Func, a, ftype, lenaw, var):
#     res = np.zeros(6)
#     stime = time.perf_counter()
  
#     try:
#         awi[0] != 0.
#     except:
#         awi = tsc2.getawi(lenaw)
        
#     stime2 = time.perf_counter()
#     if ftype == 0:
#         c = tsc2.intdei(a, awi, tsc2.fi1)
#     elif ftype > 0:
#         Func = getattr(tsc2, Func)
#         c = tsc2.intdei(a, awi, Func)
#     else:
#         if ftype == -2: Func = 'lambda ' + var + ': ' + Func
#         c = tsc2.intdei(a, awi, eval(Func))
#     etime = time.perf_counter()
#     res[0] = c[0]
#     res[1] = c[1]
#     res[2] = c[2]
#     res[3] = etime - stime2
#     res[4] = etime - stime    
#     return res

# def Quad_TSo(Func, a, ftype, lenaw, var, omega):
#     res = np.zeros(6)
#     stime = time.perf_counter()
    
#     try:
#         awo[0] != 0.
#     except:
#         awo = tsc2.getawo(lenaw)
        
#     stime2 = time.perf_counter()
#     if ftype == 0:
#         c = tsc2.intdeo(a, omega, awo, tsc2.fo1)
#     elif ftype > 0:
#         Func = getattr(tsc2, Func)
#         c = tsc2.intdeo(a, omega, awo, Func)
#     else:
#         if ftype == -2: Func = 'lambda ' + var + ': ' + Func
#         c = tsc2.intdeo(a, omega, awo, eval(Func))
#     etime = time.perf_counter()
#     res[0] = c[0]
#     res[1] = c[1]
#     res[2] = c[2]
#     res[3] = etime - stime2
#     res[4] = etime - stime    
#     return res
    
def func1(x, vals):
    return np.exp(x) * np.sin( vals[0]*x)

def func1_1(y, x):
    return y*np.sin(x) + x*np.cos(y)
    
def func1_2(y, x, a, b, c):
    return a + b*x**c*y

def func1_3(z, y, x):
    return x*y*z
    
def func1_4(z, y, x):
    return 2*np.sin(z)*np.cos(np.arctan((2*np.cos(y)-0.5+x)/(2*np.sin(y))))
    
def func1_5(z, y, x, b1, x1, b2, x2, b3,  x3,  b4, x4):
    return (x**(b1 + x1 - 1.))*(y**(b2 + x2 - 1.))*(z**(b3 + x3 - 1.))*((1.-x-y-z)**(x4+b4-1.))

@xl_func
@xl_arg('vals', 'numpy_array', ndim =2)
def callfunc(x, func, vals=[]):
    f = globals()[func]
    if len(vals) == 0:
        return f(x)
    else:
        return f(x, vals)
    
def callfunc2(x, y, func, vals=[]):
    f = globals()[func]
    if len(vals) == 0:
        return f(x,y)
    else:
        return f(x,y, *vals)

@xl_func    
def callfunc3(x, y, z, func, vals = []):
    f = globals()[func]
    if len(vals) == 0:
        return f(x,y,z)
    else:
        return f(x,y, z, *vals)

@xl_func
@xl_arg('x', 'float') # 'numpy_array', ndim=1)
@xl_arg('param', 'numpy_array<var>', ndim=2)
def Evalforx2(t, x, sfunc, param = []):
    for a_,z_ in param:
        locals()[a_] = z_ 
    locals()['x'] = x
    return eval(sfunc)


@xl_func
@xl_arg('xy', 'numpy_array', ndim=1)
@xl_arg('param', 'numpy_array<var>', ndim=2)
def Evalforxy2(t, xy, sfunc, param = []):
    for a_,z_ in param:
        locals()[a_] = z_ 
    locals()['x'] = xy[0]
    locals()['y'] = xy[1]
    return eval(sfunc)


# Solve an initial value problem for a system of ODEs.
@xl_func(category = "Scipy-Integration", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html!0")
@xl_arg('fun','str')
@xl_arg('t_span', 'numpy_array', ndim = 1)
@xl_arg('y0', 'numpy_array',ndim = 1)
@xl_arg('out','int')
@xl_arg('functype','str')
@xl_arg('method', 'str')
@xl_arg('t_eval', 'numpy_array',ndim = 1)
@xl_arg('events')
@xl_arg('options', 'dict')
@xl_arg('args', 'numpy_array',ndim = 1)
@xl_return('numpy_array', ndim=2)
def py_Solve_ivpF(fun, t_span, y0, out = 0, functype = "F", method='RK45', t_eval = None, events = None, options = {}, args = None):
    """
Solve an initial value problem for a system of ODEs using a Python function.

:param fun: Function to be solved
:param t_span =[]: Interval of integration (t0, tf).
:param y0 =[]: Initial state
:param method ='RK45': Integration method to use
:param t_eval = []: Times at which to store the computed solution, must be sorted and lie within t_span.
:param events = []: Events to track
:param options = {}: Optional keyword arguments.  See Scipy help for details
:param args = {}: Function arguments. 
    """
    # stime = time.perf_counter()
    
    if events != None:
        event = []
        for i in range(0, len(events)): 
            event.append(globals()[events[i][0]])
            event[i].terminal = events[i][1]
            event[i].direction = events[i][2]
    else:
        event = None
    
    if functype == "T":
        f = Evalforx2
        if args != None: 
            args2 = [fun]
            args2.append(args)
            args = args2
        else:
            args = [fun]
        #sol = squad.solve_ivp(f, t_span, y0, method, args = args)
    elif functype == "F": 
        f = globals()[fun]
     
    sol = squad.solve_ivp(f, t_span, y0, method, t_eval, events = event, args = args, **options)
    

    if sol.success:
        if out == 0:
            try:
                rtn = np.zeros((sol.y.shape[0]+1, sol.y.shape[1]))
            except:
                rtn = np.zeros((2, sol.y.shape[0]))
            rtn[0,:] = sol.t[:]
            rtn[1:,:] = sol.y
        elif out == 1:
            rtn = np.array(sol.t_events)
        else:
            rtn = np.array(sol.y_events)
        # rtn[0,0] = time.perf_counter() - stime
    else:
        rtn = np.array([sol.message])
    return rtn


def exponential_decay(t, y):
    return -0.5*y

def upward_cannon(t, y): return [y[1], -0.5]

def hit_ground(t, y): 
    return y[0]
    
def apex(t, y): 
    return y[1]

def lotkavolterra(t, z, a, b, c, d):
    x, y = z
    return [a*x - b*x*y, -c*y + d*x*y]

def testpoly(x, y):
    return 3*x**2 + 12*x - 4

    
# Fast Fourier Transform functions
@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.fft.fft.html!0") 
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('n', 'int')
@xl_arg('axis', 'int')
@xl_return('numpy_array', ndim=2)  
def py_fft(x, n = 0, axis = -1, overwrite_x = False):
    """
Return discrete Fourier transform of real sequence.

:param x: Array to Fourier transform.
:param n = 0: Length of the Fourier transform.
:param axis = -1: Axis along which the fft's are computed; the default is over the last axis.
:param overwrite_x = False: If True, the contents of `x` can be destroyed; the default is False.
    """
    s = x.shape
    rows = s[0]
    if n == 0: n = rows
    y = ff.fft(x, n, axis, overwrite_x)
    if type(y[0]) == np.float64:
        return y
    else:
        A = np.zeros([n, 3])
        for i in range(0, n):
            A[i,0] = y[i].real
            A[i,1] = y[i].imag
            A[i,2] = abs(y[i])*2/rows
        return A


@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.fft.fftfreq.html!0")
@xl_arg('n', 'int')
@xl_arg('d', 'float')
@xl_return('numpy_array', ndim=2)  
def py_fftfreq(n, d = 1.0):
    """
Return the Discrete Fourier Transform sample frequencies.

:param n: Window length.
:param d = 1.0: Sample spacing (inverse of the sampling rate).
    """
    return ff.fftfreq(n, d)


@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.fft.ifft.html!0")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('n', 'int')
@xl_arg('axis', 'int')
@xl_return('numpy_array', ndim=2)  
def py_ifft(x, n = 0, axis = -1, overwrite_x = False):
    """
Return discrete Fourier transform of complex sequence.

:param x: Array to Fourier transform.
:param n = 0: Length of the Fourier transform. If ``n < x.shape[axis]``, `x` is
:param axis = -1: Axis along which the fft's are computed; the default is over the
:param overwrite_x = False: If True, the contents of `x` can be destroyed; the default is False.
    """
    s = x.shape
    rows = s[0]
    cols = s[1]
    if n == 0: n = rows
    if cols == 2:
        A = np.zeros([rows], dtype = np.complex128)
        for i in range(0, rows):
            A[i] = complex(x[i,0],x[i,1])
    y = ff.ifft(A, n, axis, overwrite_x)
    if type(y[0]) == np.float64:
        return y.tolist()
    else:
        A = np.zeros([rows,2])
        for i in range(0, rows):
                A[i,0] = y[i].real
                A[i,1] = y[i].imag
        return A


# Interpolation Functions

@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.interp1d.html!0")
@xl_arg('x', 'numpy_array',ndim=1)
@xl_arg('y', 'numpy_array',ndim=1)
@xl_arg('out', 'numpy_array',ndim=1)
@xl_arg('kwargs', 'dict')
@xl_return('numpy_column')
def py_Interp1d(x, y, out, kwargs = []):
    """
Interpolate a 1-D function.

:param x: A 1-D array of real values.
:param y: A N-D array of real values. 
:param out: Output x values.
:param kwargs: Addittional keyword arguments
    """
    if len(kwargs)==0:
        f = sint.interp1d(x, y)
    else:
        f = sint.interp1d(x, y, **kwargs)
    return f(out)

@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.interp2d.html!0")
@xl_arg('x', 'numpy_array',ndim=1)
@xl_arg('y', 'numpy_array',ndim=1)
@xl_arg('z', 'numpy_array',ndim=2)
@xl_arg('xout', 'numpy_array',ndim=1)
@xl_arg('yout', 'numpy_array',ndim=1)
@xl_arg('kwargs', 'dict')
def py_Interp2d(x, y, z, xout, yout, kwargs):
    """
Interpolate over a 2-D grid.

:param x: Array defining the x data point coordinates.
:param y: Array defining the y data point coordinates.
:param z: Array defining the values of the function to interpolate at the data points.
:param xout: Array defining the output x coordinates.
:param yout: Arraydefining the output y coordinates.
:param kwargs: Addittional keyword arguments
    """
    f = sint.interp2d(x, y, z, **kwargs)
    return f(xout, yout)

@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.RectBivariateSpline.html!0")
@xl_arg('x', 'numpy_array',ndim=1)
@xl_arg('y', 'numpy_array',ndim=1)
@xl_arg('z', 'numpy_array',ndim=2)
@xl_arg('xout', 'numpy_array',ndim=1)
@xl_arg('yout', 'numpy_array',ndim=1)
@xl_arg('Outtype', 'int')
@xl_arg('kwargs', 'dict')
def py_RectBiSpline(x, y, z, xout, yout, Outtype=1, kwargs={}):
    """
Bivariate spline approximation over a rectangular mesh.

:param x: 1-D array of x coordinates in strictly ascending order.
:param y: 1-D array of y coordinates in strictly ascending order.
:param z: 2-D array of data with shape (x.size,y.size).
:param xout: 1-D array of output x coordinates in strictly ascending order.
:param yout: 1-D array of output y coordinates in strictly ascending order.
:param Outtype=1: Output index: 1=interpolated values, 2=coefficients, 3=knots, 4=residual, 5=integral from XY[0] toXY[1].
:param kwargs={}: Addittional keyword arguments
    """
    kwargs = getintkwargs(kwargs)
    bvs = sint.RectBivariateSpline(x, y, z, **kwargs)
    if Outtype == 1:
        return bvs.__call__(xout, yout)
    elif Outtype == 2:
        return [bvs.get_coeffs()]
    elif Outtype == 3:
        return bvs.get_knots()
    elif Outtype == 4:
        return bvs.get_residual()
    elif Outtype == 5:
        return bvs.integral(xout[0], xout[1], yout[0], yout[1])
    else:
        return 'Invalid Outtype'


@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.griddata.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_arg('kwargs','dict')
@xl_return('numpy_array', ndim=2)  
def py_GridData1(x, y, outx, kwargs = {}):
    """
Interpolate unstructured 1-dimensional data.

:param x: Data point x coordinates. 
:param y: Data values.
:param outx: Points at which to interpolate data.
:param kwargs = {}: Addittional keyword arguments
    """

    return sint.griddata(x, y, outx, **kwargs)
    
@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.griddata.html!0")
@xl_arg('points', 'numpy_array', ndim=2)
@xl_arg('values', 'numpy_array', ndim=1)
@xl_arg('xi', 'numpy_array', ndim=2)
@xl_arg('kwargs','dict')
@xl_return('numpy_array', ndim=2)  
def py_GridData2(points, values, xi, kwargs = {}):
    """
Interpolate unstructured D-dimensional data.

:param x: Data point coordinates. 
:param y: Data values.
:param outx: Points at which to interpolate data.
:param kwargs = {}: Addittional keyword arguments
    """
    return sint.griddata(points, values, xi, **kwargs)

#@xl_func
#@xl_arg("x", ndim=2)
#@xl_ret(expand='table')
def rtnarray2(x):
    return x
    
@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.CubicSpline.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_arg('axis', 'int')
@xl_arg('bctype', 'str')
@xl_return('numpy_array', ndim=2)
def py_CubicSplineS(x, y, outx, axis = 0, bctype = ''):
    """
Cubic spline data interpolator. End conditions specified with 2x2 string:
     'not-a-knot' (default), 'periodic', 'clamped', or 'natural'.

:param x: 1-d array containing values of the independent variable.
:param y: Array containing values of the dependent variable.
:param outx: 1-d array containing location of interpolation points.
:param axis = 0: Axis along which `y` is assumed to be varying.
:param bctype = '': Boundary condition type.
    """
    if bctype == '': bctype = 'natural'
    cs = sint.CubicSpline(x, y, axis, bctype)
    return cs(outx)

@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.CubicSpline.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_arg('axis', 'int')
@xl_arg('bctype', 'var')
@xl_arg('extrapolate', 'bool')
@xl_return('numpy_array', ndim=2)
def py_CubicSpline(x, y, outx, axis = 0, bctype = (), extrapolate = False):
    """
Cubic spline data interpolator. End conditions specified with 2x2 matrix.

:param x: 1-d array containing values of the independent variable.
:param y: Array containing values of the dependent variable.
:param outx: 1-d array containing location of interpolation points.
:param axis = 0: Axis along which `y` is assumed to be varying.
:param bctype = '': Boundary condition type.
    """
    if bctype == (): bctype = ((2, 0.0),(2,0.0))
    cs = sint.CubicSpline(x, y, axis, bctype, extrapolate)
    return cs(outx)
    
@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.barycentric_interpolate.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_arg('kwargs','dict')
@xl_return('numpy_array', ndim=2)
def py_BarycentricInterp(x, y, outx, kwargs = {}):
    """
Convenience function for polynomial interpolation.

:param x: 1-d array of x coordinates of the points the polynomial should
:param y: The y coordinates of the points the polynomial should pass through.
:param outx: Points to evaluate the interpolator at.
:param kwargs = {}: Addittional keyword arguments
    """
    return sint.barycentric_interpolate(x, y, outx, **kwargs)

@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.PchipInterpolator.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_return('numpy_column')
def py_Pchip(x, y, outx, extrapolate):
    """
PCHIP 1-d monotonic cubic interpolation.

:param x: A 1-D array of monotonically increasing real values.
:param y: A 1-D array of real values. `
:param outx: A 1-D array interpolation point coordinates.
:param extrapolate: Whether to extrapolate to out-of-bounds points based on first and last intervals.
    """
    pci = sint.PchipInterpolator(x, y, extrapolate=extrapolate)
    return pci.__call__(outx)

@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.Akima1DInterpolator.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_arg('out', 'int')
@xl_return('numpy_array', ndim=2)  
def py_Akima1D(x, y, outx, out = 1):
    """
Akima interpolator

:param x: 1-D array of monotonically increasing real values.
:param y: 1-D array of real values.
:param outx: 1-D array of output x locations
:param out = 1: Output index: 1 = interpolatd y values, 2 = derivatives, 3 = antiderivatives, 4 = roots.
    """
    aki = sint.Akima1DInterpolator(x, y)
    if out == 1:
        rtn = aki.__call__(outx)
    elif out == 2:
        rtn =  aki.derivative()
    elif out == 3:
        rtn =   aki.antiderivative()
    elif out == 4:
        rtn =   aki.roots()
    else:
        return "Invalid out value"
    return rtn

@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.krogh_interpolate.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_arg('kwargs','dict')
@xl_return('numpy_array', ndim=2)
def py_KroghInterp(x, y, outx, kwargs = {}):
    """
Convenience function for polynomial interpolation.

:param x: Known x-coordinates.
:param y: Known y-coordinates.
:param outx: x-coordinates of output points.
:param kwargs = {}: Addittional keyword arguments
    """
    return sint.krogh_interpolate(x, y, outx, **kwargs)

    
@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.UnivariateSpline.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_arg('Outtype', 'int')
@xl_arg('kwargs','dict')
@xl_return('numpy_array', ndim=2)
def py_UniSpline(x, y, outx, Outtype=1, kwargs={}):
    """
One-dimensional smoothing spline fit to a given set of data points.

:param x: 1-D array of independent input data. Must be increasing.
:param y: 1-D array of dependent input data, of the same length as `x`.
:param outx: x-coordinates of output points
:param Outtype=1: Output type index: 1 = interpolated values, 2 = derivatives, 3 = coefficients, 4 = knots, 5 = residual, 6 = integral, 7 = roots
:param kwargs={}: Addittional keyword arguments
    """

    f = sint.UnivariateSpline(x, y, **kwargs)
    if Outtype == 1:
        rtn = f.__call__(outx)
    elif Outtype == 2:
        rtn = f.derivatives(outx)
    elif Outtype == 3:
        rtn = f.get_coeffs()
    elif Outtype == 4:
        rtn = f.get_knots()
    elif Outtype == 5:
        rtn = f.get_residual()
    elif Outtype == 6:
        rtn = f.integral(outx[0], outx[1])
    elif Outtype == 7:
        rtn = f.roots()
    else:
        return 'Invalid Outtype value'
    return rtn


@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.splev.html!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('outx', 'numpy_array', ndim=1)
@xl_arg('kwargs','dict')
@xl_return('numpy_array', ndim=2)
def py_Splev(x, y, outx, kwargs ={}):
    """
Evaluate a B-spline or its derivatives.

:param x: 1-D array of independent input data. Must be increasing.
:param y: 1-D array of dependent input data, of the same length as `x`.
:param outx: x-coordinates of output points
:param kwargs ={}: Addittional keyword arguments
    """
    kwargs = getintkwargs(kwargs)
    tck = sint.splrep(x, y, **kwargs)
    return sint.splev(outx, tck)


@xl_func(category = "Scipy-Interpolation",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.Rbf.html!0")
@xl_arg('xyz', 'numpy_array', ndim=2)
@xl_arg('outxy', 'numpy_array', ndim=2)
@xl_arg('kwargs','dict')
@xl_return('numpy_column')
def py_RBF(xyz, outxy, kwargs={}):
    """
Radial basis function approximation/interpolation of n-dimensional scattered data.

:param xyz: x, y, z, ..., d, where x, y, z, ... are the coordinates of the nodes and d is the array of values at the nodes
:param outxy: xy-coordinates of output points
:param kwargs={}: Addittional keyword arguments
    """
    #kwargs = getkwargs(kwargs)
    ndims = xyz.shape[1]
    xyzlist = []
    for i in range(0,ndims):
        xyzlist.append(xyz[:,i])
    if ndims > 2:
        outxylist = []
        for i in range(0,ndims-1):
            outxylist.append(outxy[:,i])
    else:
        outxylist = [outxy]
    rbf = sint.Rbf(*xyzlist, **kwargs)
    return rbf(*outxylist)


@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/constants.html!0")
@xl_arg('cname', 'str')
def py_getconst(cname):
    const = getattr(scipy.constants, cname)
    return const
    
@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/constants.html!0")
@xl_arg('cname', 'str')
@xl_arg('rtntype', 'str')
@xl_arg('NameIndex', 'int')
def py_getcodata(cname, rtntype = 'value', NameIndex = None):
    if rtntype == "value":
        return scipy.constants.value(cname)
    elif rtntype == "unit":
        return scipy.constants.unit(cname)
    elif rtntype == "precision":
        return scipy.constants.precision(cname)
    elif rtntype == "find":
        names = scipy.constants.find(cname)
        if NameIndex == None:
            return names
        else:
            return names[NameIndex]
    else: 
        return "Invalid return type"

@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/constants.html!0")
def py_ConvertTemp(temp, old_scale, new_scale):
    return scipy.constants.convert_temperature(temp, old_scale, new_scale)
 
@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/constants.html!0") 
def py_nu2lambda(nu):
    return scipy.constants.nu2lambda(nu)

@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/constants.html!0")
def py_lambda2nu(lamb):
    return scipy.constants.lambda2nu(lamb)

@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/special.factorial.html!0")
@xl_arg('n', 'numpy_array<int>', ndim=1) 
@xl_arg('exact', 'bool')
@xl_return('numpy_array<var>')
def py_fact(n, exact = False):
    res = scipy.special.factorial(n, exact = exact)
    if exact: 
        for i in range(0, res.shape[0]):
            if res[i] > 1E15: res[i] = str(res[i])
    return res

@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.lambertw.html")
@xl_arg('z', 'numpy_array', ndim=2) 
@xl_arg('k', 'int')
@xl_arg('tol', 'float')
@xl_arg('RtnComplex', 'bool')
@xl_return('numpy_array')
def py_lambertw(z, k = 0, tol = 1e-8, RtnComplex = False):
    if z.shape[1] == 2: 
        z = z[:,0] + 1j * z[:,1]
        RtnComplex = True
    res = scipy.special.lambertw(z, k, tol)
    if RtnComplex:
        resa = np.zeros((z.shape[0],2))
        try:
            resa[:,0] = res.real
            resa[:,1] = res.imag
        except:
            res = res[:].real
            resa[:,0] = res[:,0]
            res = res[:].imag
            resa[:,1] = res[:,0]
        return resa
    else:
        return res

@xl_func(category = "Scipy",  help_topic="https://docs.scipy.org/doc/scipy/reference/constants.html!0")
@xl_arg('parama', 'numpy_array', ndim=2)  #'var[]')
@xl_arg('nrows', 'int')
@xl_return('numpy_array')
def py_callfuncS(func, parama = None, nrows = 0):
    func = getattr(special, func) #PythonSpecialFuncs3, func)
    if (parama is None) == False:
        parama = getargs2(parama, nrows)
    res = func(*parama)
    if type(res)  == np.float64:
        return np.array([res])
    else:
        try:
            cols = res.shape[1]
        except:
            res = np.array(res)
        try:
            return res
        except:
            try:
                return res[0]
            except:
                return np.array(res)

def xl_callfuncSp(func, x):
    func = getattr(PythonSpaceFuncs3, func)
    return func(x)
 
##@xl_func 
def xl_callfuncDist(func, x, args = None):
    func = getattr(PythonSpaceFuncs3, func)
    if args == None:
        res = func(x)
    else:
        res = func(x, args)
    if type(res) != np.ndarray:
        res = np.array([res])
    return res
    
##@xl_func
#@xl_arg('x', ndims=2)
def xl_callfuncDistm(x):
    #func = getattr(PythonSpaceFuncs3, func)
    res = PythonSpaceFuncs3.py_pdist(x)
    return res

# def xl_callfuncSt(func, x, params = None):
    # func = getattr(PythonStatsFuncs3, func)
    # if params is None:
        # kwargs = {}
    # else:
        # i = iter(params)
        # kwargs = dict(zip(i,i))
    # return func(x, kwargs)

# Stats
@xl_func(category = "Scipy-Stats",  help_topic="https://docs.scipy.org/doc/scipy/reference/stats.html!0")
@xl_arg('mod', 'str')
@xl_arg('kwargs', 'dict')
@xl_arg('out','int')
@xl_return('numpy_array<var>')
def py_Stats(func, mod = None, x = None, kwargs = {}, out = 1):
    
    if mod is not None:
        mod = getattr(st, mod)
    else:
        mod = st
    func = getattr(mod, func)
    if kwargs == {}:
        res = func(x)
    else:
        for  key in kwargs:
            if type(kwargs[key]) == float:
                try:
                    if kwargs[key] - int(kwargs[key]) == 0 : kwargs[key] = int(kwargs[key])
                except:
                    pass
        if x is None:
            res = func(**kwargs)
        else:
            res = func(x, **kwargs)
    res = res[out-1]
    if type(res) == np.ndarray:
        if res.ndim == 2:
            return res
        else:
            return np.array([res])
    else:
        if type(res) == tuple:
            return np.array(res)
        else:
            return np.array([res])

@xl_func(category = "Scipy-Stats",  help_topic="https://docs.scipy.org/doc/scipy/reference/stats.html!0")
@xl_arg('x')
@xl_arg('kwargs', 'dict')
@xl_arg('out','int')
@xl_return('numpy_array<var>', ndim = 2)
def py_StatDist(dist, method = None, x = None, kwargs = {}, out = 1):
    
    mod = st
    dist = getattr(mod, dist)
    if method is not None:
        dist = getattr(dist, method)

    
    if kwargs == {}:
        res = dist(x)
    else:
        for  key in kwargs:
            if type(kwargs[key]) == float:
                try:
                    if kwargs[key] - int(kwargs[key]) == 0 : kwargs[key] = int(kwargs[key])
                except:
                    pass
        if x is None:
            res = dist(**kwargs)
        else:
            res = dist(x, **kwargs)

    if type(res) == np.ndarray:
        if res.ndim == 2:
            return res
        else:
            return np.array([res])
    else:
        if type(res) == tuple:
            return np.array(res)
        else:
            return np.array([res])

#@xw.func
def xl_callfuncSt0(func, args, optargs = {}):
    func = getattr(PythonStatsFuncs3, func)
    kwargs = dict(optargs[i:i+2] for i in range(0, len(optargs), 2))
    if kwargs == {}:
        res = func(args)
    else:
        for indx in kwargs:
            val = kwargs[indx]
            if type(val) is float:
                if np.mod(val,1) == 0.0: kwargs[indx] = np.int(val)
        res = func(args, kwargs)
    try:
        return res.tolist()
    except:
        return res
        
#@xw.func
def xl_callfuncSt00(func, args):
    func = getattr(PythonStatsFuncs3, func)
    
    res = func(args)
    
    try:
        return res[0],res[1]
    except:
        return res
        
#@xw.func
def xl_callfuncSt2(func, x, y, args = {}):
    func = getattr(PythonStatsFuncs3, func)
    kwargs = dict(args[i:i+2] for i in range(0, len(args), 2))
    res = func(x, y, kwargs)
    try:
        return res.tolist()
    except:
        return res
        
#@xw.func
def xl_callfuncSt3(func, x, y, v, args = {}):
    func = getattr(PythonStatsFuncs3, func)
    kwargs = dict(args[i:i+2] for i in range(0, len(args), 2))
    res = func(x, [y, v], kwargs)
 # End xlwSciPy3-dev   
    
def checkparray(params):
    i = iter(params)
    kwargs = dict(zip(i,i))
    return kwargs['limits']

# def py_timesolversD(K, b, its):
#     timea = np.zeros((2,10))
#     timea[0,0] = time.perf_counter()
#     for i in range(0, its):
#         res = xl_solve1(K, b)
#     timea[0,1] = time.perf_counter()
#     timea[1,1] = res[0]
#     #return timea.tolist()

#     for i in range(0, its):
#         res = xl_solve2(K, b)
#     timea[0,2] = time.perf_counter()
#     timea[1,2] = res[0]

#     for i in range(0, its):
#         res = xl_solve3(K, b)
#     timea[0,3] = time.perf_counter()
#     timea[1,3] = res[0]

#     for i in range(0, its):
#         res = xl_solve4(K, b)
#     timea[0,4] = time.perf_counter()
#     timea[1,4] = res[0]
#     return timea.tolist()
    
@xl_func
def py_time():
    rtn = time.perf_counter()
    return rtn

@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html#scipy.optimize.brentq!0")
@xl_arg('f_args','float[]')
@xl_arg('ftype','int')
@xl_arg('maxiter','int')
@xl_return('var[][]') 
def py_Brent(func, a, b, f_args='', ftype = 1, fun_mod = '', xtol=1e-8, rtol=1e-8, maxiter=100, full_out=False, disp=True):
    """
Uses Brent's method to find a zero of the function `func'.

:param func: Python or lambda function returning a number.
:param a: One end of the bracketing interval :math:`[a, b]`.
:param b: The other end of the bracketing interval :math:`[a, b]`.
:param f_args='': Arguments for func
:param ftype = 1: Function type: 1=Python function, 2=lambda function.
:param fun_mod = '': Function module name, required if not in pyScipy
:param xtol=1e-8: The computed root ``x0`` will satisfy ``np.allclose(x, x0,
:param rtol=1e-8: The computed root ``x0`` will satisfy ``np.allclose(x, x0,
:param maxiter=100: if convergence is not achieved in maxiter iterations, an error is raised
:param full_out=False: If `full_output` is False, the root is returned.
:param disp=True: If True, raise RuntimeError if the algorithm didn't converge.
    """
    stime = time.perf_counter()
    
    if ftype == 1:
        if fun_mod == '':
            fun = globals()[func]
        else:
            mod = __import__(fun_mod)
            fun = getattr(mod, func)
    else:
        fun = eval(func)
    
    if type(f_args) == str:
        res = sopt.brentq(fun, a, b, xtol = xtol, rtol = rtol, maxiter = maxiter, full_output = full_out, disp = disp)
    else:
        f_args = tuple(f_args)
        res = sopt.brentq(fun, a, b, args = f_args, xtol = xtol, rtol = rtol, maxiter = maxiter, full_output = full_out, disp = disp)
    if full_out:
        return [[res[0], res[1].converged], ['', res[1].iterations],['',time.perf_counter() - stime]]
    else:
        return res

@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html#scipy.optimize.brentq!0")
@xl_arg('rowargs', 'numpy_array', ndim = 1)
@xl_arg('collargs', 'numpy_array',  ndim = 1)
@xl_arg('addargs', 'numpy_array',  ndim = 1)
@xl_arg('maxiter', 'int')
@xl_arg('ftype','int') 
@xl_return('numpy_array', ndim=2)       
def py_BrentA(func, a, b, rowargs, collargs, ftype = 1, addargs = '', xtol = 1E-8, rtol = 1E-8, maxiter = 50, disp = None):
    """
Use Brent's method to find a zero of the array function `func'

:param func: Python or lambda function returning a number.
:param a: One end of the bracketing interval :math:`[a, b]`.
:param b: The other end of the bracketing interval :math:`[a, b]`.
:param rowargs: Single  column list of arguments for each output row.
:param collargs: Single row list of arguments for each output column.
:param ftype = 1: Function type: 1=Python function, 2=lambda function.
:param addargs ='': Addittional function arguments; forftype=1 only.
:param xtol=1e-8: The computed root ``x0`` will satisfy ``np.allclose(x, x0,
:param rtol=1e-8: The computed root ``x0`` will satisfy ``np.allclose(x, x0,
:param maxiter=100: if convergence is not achieved in maxiter iterations, an error is raised
:param disp=True: If True, raise RuntimeError if the algorithm didn't converge.
    """
    stime = time.perf_counter()
    full_out = False
    if ftype == 1:
        fun = globals()[func]
    else:
        fun = eval(func)
    resa = np.zeros((rowargs.shape[0], collargs.shape[0]))
    
    j = 0
    for colval in collargs:
        i = 0
        for rowval in rowargs:
            if type(addargs) != str:
                args = (rowval, colval, addargs)
            else:
                args = (rowval, colval)
            res = sopt.brentq(fun, a, b, args = args, xtol = xtol, rtol = rtol, maxiter = maxiter, full_output = full_out) #, disp = disp)
            resa[i,j] = res
            i = i+1
        j=j+1
    resa[0,0] = time.perf_counter()-stime    
    return resa
        
def TempFunc(T, epsilon, alpha):
    return 0.000000094083*epsilon*T**4+0.767*(T-320)**1.25-1005.6*alpha-1129.5-53.

def FindDNA(x, Ax, Mom, addargs):   
 
    A = addargs[0]
    B = addargs[1]
    C = addargs[2]
    D = addargs[3]
    E = addargs[4]
    F = addargs[5]
    G = addargs[6]
    
    ecc = Mom*1000/Ax
    
    return A*x**3+(B-C*ecc)*x**2+(D-ecc*E)*x+Mom*1000/Ax*F-G




     
@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize_scalar.html#scipy.optimize.minimize_scalar!0")
def py_MinimizeFS(Func, bracket = None, bounds = None, args = None,  smethod = 'Brent', tolval = None, options = None, ftype = 2):
    """
Minimization of scalar function of one variable.

:param Func: Objective function.
:param bracket = None: For methods 'brent' and 'golden', `bracket` defines the bracketing
:param bounds = None: For method 'bounded', `bounds` is mandatory and must have two items
:param args = None: Extra arguments passed to the objective function.
:param smethod = 'Brent': Type of solver. Should be one of: Brent, Bounded,Golden, custom (a callable object).
:param tolval = None: Tolerance for termination. For detailed control, use solver-specific
:param options = None: A dictionary of solver options.
:param ftype = 2: Function type: 1=Python function, 2=string function
    """
    stime = time.perf_counter()
    if ftype == 1:
        pfun = globals()[Func]
    else:
        pfun = eval(Func)

    if options == None:
        opt = None
    else:
        options = list(options)    
        opt = {options[i][0]: options[i][1] for i in range(0, len(options))} 
        for key, value in opt.items():
            if value - int(value) == 0: opt[key]  = int(value) 
    
    res = sopt.minimize_scalar(pfun, bracket = bracket, bounds = bounds, method = smethod, tol = tolval, options = opt)
    
    rtna = np.zeros((3,2))
    rtna[0,0] = res.x
    rtna[:,1] = [res.nfev, res.nit, time.perf_counter() - stime]
    return rtna
    

@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize.html#scipy.optimize.minimize!0")
@xl_arg('MFunc', 'var[]')
@xl_arg('x0', 'numpy_array', ndim=1)
@xl_return('numpy_array')
def py_MinimizeFV(MFunc, x0, Values = None, jac = None, hess = None, hessp = None, bounds = None, constraints = None, tolval = None, callback = None, options = None, constype = 1):
    """
Minimization of scalar function of one or more variables.

:param MFunc: The objective function to be minimized.
:param x0: Initial guess. Array of real elements of size (n,), where 'n' is the number of independent variables.
:param Values = None: Extra arguments passed to the objective function and its derivatives.
:param jac = None: Method for computing the gradient vector. Only for CG, BFGS, Newton-CG, L-BFGS-B, TNC, SLSQP, dogleg, trust-ncg, trust-krylov, trust-exact and trust-constr.
:param hess = None: Method for computing the Hessian matrix. Only for Newton-CG, dogleg, trust-ncg,  trust-krylov, trust-exact and trust-constr.
:param hessp = None: Hessian of objective function times an arbitrary vector p. Only for Newton-CG, trust-ncg, trust-krylov, trust-constr.
:param bounds = None: Bounds on variables for L-BFGS-B, TNC, SLSQP and trust-constr methods.
:param constraints = None: Constraints definition (only for COBYLA, SLSQP and trust-constr).
:param tolval = None: Tolerance for termination. 
:param callback = None: Called after each iteration.
:param options = None: A dictionary of solver options.
:param constype = 1: Constraint type: 1= Python function, 2= lambda function
    """

    stime = time.perf_counter()
    Func = MFunc[0]
    smethod =MFunc[1]
    pfun = globals()[Func]
    
    methodlist = ['Nelder-Mead', 'Powell', 'CG', 'BFGS', 'Newton-CG', 'L-BFGS-B', 'TNC', 'COBYLA', 'SLSQP', 'dogleg', 'trust-ncg']
    if type(smethod) != str: 
        smethod = methodlist[int(smethod)-1]
        
    
    
    args = [jac, hess, hessp, callback]
    for i in range(0, 4):
        if args[i] != None:
            args[i] = globals()[args[i]]
    [jac, hess, hessp, callback] = args
      
    #if bounds == "": bounds = None
    if constraints == None: #"": 
        cons = None
    else:
        if constype == 1:
            cons = getconstraints(constraints)
        elif constype == 2:
            cons = getconstraintsl(constraints)
        else:
            cons = constraints
 
    #if tolval == 0.0: tolval = None
    
    if options == None:
        opt = None
    else:
        options = list(options)    
        opt = {options[i][0]: options[i][1] for i in range(0, len(options))} 
        for key, value in opt.items():
            if value - int(value) == 0: opt[key]  = int(value) 
    if cons ==  None:
        if Values == None:
            res = sopt.minimize(pfun, x0, method = smethod, jac = jac, hess = hess, hessp = hessp, bounds = bounds, tol = tolval, callback = callback, options = opt)
        else:
            res = sopt.minimize(pfun, x0, args = Values, method = smethod, jac = jac, hess = hess, hessp = hessp, bounds = bounds, tol = tolval, callback = callback, options = opt)
    else:
        if Values == None:
            res = sopt.minimize(pfun, x0, method = smethod, jac = jac, hess = hess, hessp = hessp, bounds = bounds, constraints = cons, tol = tolval, callback = callback, options = opt)
        else:
            res = sopt.minimize(pfun, x0, args = Values, method = smethod, jac = jac, hess = hess, hessp = hessp, bounds = bounds, constraints = cons, tol = tolval, callback = callback, options = opt)
    ncols = res.x.shape[0]
    if ncols < 2: ncols= 2
    rtna = np.zeros((4,ncols))
    rtna[0,0:ncols] = res.x
    rtna[1,0] = res.fun
    rtna[1:4,1] = [0, time.perf_counter() - stime, res.x.ndim]
    #rtna = rtna.tolist()  
    #rtna[0][1] = str(res.success)
    #rtna[1][1] = res.message
    return rtna
    #return [res.x, res.fun, [str(res.success), res.message, time.perf_counter() - stime, res.x.ndim]]

def testmin(ctype):
    if ctype == 1:
        const = [["type", "eq", "ineq"],["fun", "eqfun", "ineqfun"],["jac", "eqjac", "ineqjac"]]
    elif ctype == 2:
        const = [["type", "eq", "ineq"],["fun", "lambda x: np.array([x[0]**3 - x[1]])", "lambda x: np.array([x[1] - 1])"],["jac", "lambda x: np.array([3.0*(x[0]**2.0), -1.0])", "lambda x: np.array([0.0, 1.0])"]]
    else:
        const = ({"type": "eq", "fun": lambda x: np.array([x[0]**3 - x[1]]), "jac": lambda x: np.array([3.0*(x[0]**2.0), -1.0])}, {"type": "ineq", "fun": lambda x: np.array([x[1] - 1]), "jac": lambda x: np.array([0.0, 1.0])})

    res = py_MinimizeFV("func", [-1.0, 1.0], -1.0, "SLSQP", "func_deriv", "", "", const, 0.000001, "", "", constype = ctype)
    return res

def getconstraints(constraints):
    cons = []
    for i in range(1, len(constraints)):
        consx = {}
        consx[constraints[0][0]] = str(constraints[0][i])
        for j in range(1,3):
            consx[constraints[j][0]] =  globals()[constraints[j][i]]
        cons.append(consx)
    return cons

def getconstraintsl(constraints):
    cons = []
    for i in range(1, len(constraints)):
        consx = {}
        consx[constraints[0][0]] = str(constraints[0][i])
        for j in range(1,3):
            consx[constraints[j][0]] =  eval(constraints[j][i])
        cons.append(consx)
    return cons
    
def eqfun(x):
    return np.array([x[0]**3 - x[1]])

def eqjac(x):
    return np.array([3.0*(x[0]**2.0), -1.0])

def ineqfun(x):
    return np.array([x[1] - 1])

def ineqjac(x):
    return np.array([0.0, 1.0])

@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.root.html#scipy.optimize.root!0")
@xl_arg('SFunc', 'var[]')
@xl_arg('x0', 'numpy_column')
@xl_arg('Targets', 'float[]')
@xl_arg('Values', 'numpy_array<var>',ndim = 2)
#@xl_return('numpy_array')
def py_SolveFS(SFunc, x0 = [], Targets = '', Values = [], TransposeVals = True, jac = '', tolval = 1e-8, callback = '', out = 1, Usepc = False, **kwargs):
    """
Find a root of a vector function.

:param SFunc: A vector function to find a root of.
:param x0 = '': Initial guess.
:param Targets = '': Array of target values
:param Values = '': Extra arguments passed to the objective function and its Jacobian.
:param TransposeVals = '': Boolean, default = True. Set to False if Values arrays are passed as 1 or more horizontal rows.
:param jac = '': If `jac` is a Boolean and is True, `fun` is assumed to return the
:param tolval = 1e-7: Tolerance for termination. For detailed control, use solver-specific
:param callback = '': Optional callback function. It is called on every iteration as
:param options = '': A dictionary of solver options. E.g. `xtol` or `maxfev`, see
:param out = 1: Output index; 1 = results, 2 = [number iterations, message, solve time]
    """

    stime = time.perf_counter()
    
    Func = SFunc[0]
    if len(SFunc) > 2:
        fun_mod = SFunc[2]
    else:
        fun_mod = ''
    if type(SFunc[1])  == str:
        smethod = SFunc[1]
    else:
        methods = ['hybr', 'lm', 'broyden1', 'broyden2', 'anderson', 'linearmixing', 'diagbroyden', 'excitingmixing', 'krylov', 'df-sane']
        smethod = methods[int(SFunc[1])-1]
    if fun_mod == '':
        pfun = globals()[Func]
    else:
        mod = __import__(fun_mod)
        pfun = getattr(mod, Func)
    # pfun = globals()[Func]
    if type(x0) != np.ndarray: 
        try:
            x0 = np.zeros((int(Values[0]), int(Values[1])), float)
        except:
            pass
    if len(Values) == 0: TransposeVals = False
    if type(Values) == np.ndarray:
        if TransposeVals == True: Values = np.transpose(Values)
        Values = Values.tolist()
        TransposeVals = False 
    if TransposeVals == True:
        if type(Values[0]) == list:
            Values = list(map(list, zip(*Values)))
        if type(Targets) == list:
            Values.insert(0, Targets)
    elif type(Values) == list:
        if type(Targets) == list:
            Values.insert(0, Targets)
    else:
        if type(Targets) == list:
            Values = [Targets]

    if jac == '' : 
        fjac = None
    else:
        fjac = globals()[jac]
    if callback == '' : 
        cfun = None
    else:
        cfun = globals()[callback]
    if Usepc:  return py_SolveFSPC(Func, Values, smethod, tolval, out)
    
    if kwargs == '':
        opt = None
    else:
        # options = list(options)
        
        # opt = {options[i][0]: options[i][1] for i in range(0, len(options))} 
        for key, value in kwargs.items():
            if value - int(value) == 0: kwargs[key]  = int(value) 

    if len(Values) == 0:
        res = sopt.root(pfun, x0, method = smethod)
    else:
        res = sopt.root(pfun, x0, Values, method = smethod, jac = fjac, tol = tolval, callback = cfun, options = kwargs)
    
    try:
        finished = res.nit
    except:
        finished = res.success
    xshape = np.array(res.x).shape
    #return np.array(xshape)
    if len(xshape) == 1:
        rtna = np.zeros((xshape[0],6))
        rtna[:,0] = res.x
        rtna[:,1] = res.fun
        rtna[0,4] =  time.perf_counter() - stime
        rtna[0,5] = res.x.ndim
        rtna = rtna.tolist()
        rtna[0][2] = finished
        rtna[0][3] = res.message
    else:
        if out == 1:
            rtna = res.x
        else:
            rtna = [[res.nit], [res.message], [time.perf_counter() - stime]]    
    return rtna

        
def py_SolveFSPC(Func, values, smethod, tolval, out = 1):
    stime = time.perf_counter()
    pfun = globals()[Func]
    
    nx = int(values[0][0])
    ny = int(values[0][1])
    hx, hy = 1./(nx-1), 1./(ny-1)
    P_left, P_right = values[0][2], values[0][3]
    P_top, P_bottom = values[0][4], values[0][5]
    M = get_preconditioner(nx, ny, hx, hy)
    guess = np.zeros((nx, ny), float)
    lvalues = [values]
    solveopt = {'disp': False, 'jac_options': {'inner_M': M}}
    res = sopt.root(pfun, guess, values, method = smethod, tol = tolval, options = solveopt)
    rtn = res.fun 
    if res.x.ndim == 1: 
        resx = [res.x] 
        return [resx, rtn, [res.nit, res.message, time.perf_counter() - stime]]
    else:
        if out == 1:
            rtna = res.x.tolist()
        else:
            rtna = [[res.nit], [res.message], [time.perf_counter() - stime]]    
        return rtna    
        
# def xl_callfuncDist(func, x, args = None):
#     func = getattr(PythonSpaceFuncs3, func)
    
   
@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.root.html#scipy.optimize.root!0")
@xl_arg('args', 'numpy_array',ndim=1)
def py_FindRoots(fun, x0, args = None):
    """
Find a root of a vector function.

:param fun: A vector function to find a root of.
:param x0: Initial guess.
:param args = None: Extra arguments passed to the objective function and its Jacobian.
    """
    pfun = globals()[fun]
    if type(args) != np.ndarray:
        res = sopt.root(pfun, x0)
    else:
        res = sopt.root(pfun, x0, args = args)
    return [res.x] 

def testfun(x):
    #return [x[0]**3-x[1]**2, x[1]**3-5]
    return [x[0] + 0.5 * (x[0] - x[1])**3 - 1.0, 0.5 * (x[1] - x[0])**3 + x[1]]

def testjac(x):
    return np.array([[1 + 1.5 * (x[0] - x[1])**2, -1.5 * (x[0] - x[1])**2], [-1.5 * (x[1] - x[0])**2, 1 + 1.5 * (x[1] - x[0])**2]])


#from scipy.optimize import root
#from numpy import cosh, zeros_like, mgrid, zeros
# parameters

def solvetut1(P, values):
    
    try:
        nx = int(values[1][0])
        ny = int(values[1][1])
        P_left, P_right = values[1][2], values[1][3]
        P_top, P_bottom = values[1][4], values[1][5]
    except:
        nx = int(values[0][0])
        ny = int(values[0][1])
        P_left, P_right = values[0][2], values[0][3]
        P_top, P_bottom = values[0][4], values[0][5]
        
    hx, hy = 1./(nx-1), 1./(ny-1)
    return residual1(P, hx, hy, P_left, P_right, P_top, P_bottom)

def residual1(P, hx, hy, P_left, P_right, P_top, P_bottom):

    d2x = np.zeros_like(P)
    d2y = np.zeros_like(P)
    d2x[1:-1] = (P[2:] - 2*P[1:-1] + P[:-2]) / hx/hx
    d2x[0] = (P[1] - 2*P[0] + P_left)/hx/hx
    d2x[-1] = (P_right - 2*P[-1] + P[-2])/hx/hx
    d2y[:,1:-1] = (P[:,2:] - 2*P[:,1:-1] + P[:,:-2])/hy/hy
    d2y[:,0] = (P[:,1] - 2*P[:,0] + P_bottom)/hy/hy
    d2y[:,-1] = (P_top - 2*P[:,-1] + P[:,-2])/hy/hy
    return d2x + d2y + 5*np.cosh(P).mean()**2
    

def get_preconditioner(nx, ny, hx, hy):
    """Compute the preconditioner M"""
    diags_x = np.zeros((3, nx))
    diags_x[0,:] = 1/hx/hx
    diags_x[1,:] = -2/hx/hx
    diags_x[2,:] = 1/hx/hx
    Lx = spdiags(diags_x, [-1,0,1], nx, nx)
    diags_y = np.zeros((3, ny))
    diags_y[0,:] = 1/hy/hy
    diags_y[1,:] = -2/hy/hy
    diags_y[2,:] = 1/hy/hy
    Ly = spdiags(diags_y, [-1,0,1], ny, ny)
    J1 = kron(Lx, np.eye(ny)) + kron(np.eye(nx), Ly)
    # Now we have the matrix `J_1`. We need to find its inverse `M` --
    # however, since an approximate inverse is enough, we can use
    # the *incomplete LU* decomposition
    J1_ilu = spilu(J1)
    # This returns an object with a method .solve() that evaluates
    # the corresponding matrix-vector product. We need to wrap it into
    # a LinearOperator before it can be passed to the Krylov methods:
    M = LinearOperator(shape=(nx*ny, nx*ny), matvec=J1_ilu.solve)
    return M

def rosen(x):
    #"""The Rosenbrock function"""
    return sum(100.0*(x[1:]-x[:-1]**2.0)**2.0 + (1-x[:-1])**2.0)

def rosen_der(x):
    xm = x[1:-1]
    xm_m1 = x[:-2]
    xm_p1 = x[2:]
    der = np.zeros_like(x)
    der[1:-1] = 200*(xm-xm_m1**2) - 400*(xm_p1 - xm**2)*xm - 2*(1-xm)
    der[0] = -400*x[0]*(x[1]-x[0]**2) - 2*(1-x[0])
    der[-1] = 200*(x[-1]-x[-2]**2)
    return der

def rosen_hess(x):
    x = np.asarray(x)
    H = np.diag(-400*x[:-1],1) - np.diag(400*x[:-1],-1)
    diagonal = np.zeros_like(x)
    diagonal[0] = 1200*x[0]**2-400*x[1]+2
    diagonal[-1] = 200
    diagonal[1:-1] = 202 + 1200*x[1:-1]**2 - 400*x[2:]
    H = H + np.diag(diagonal)
    return H

def rosen_hess_p(x, p):
    x = np.asarray(x)
    Hp = np.zeros_like(x)
    Hp[0] = (1200*x[0]**2 - 400*x[1] + 2)*p[0] - 400*x[0]*p[1]
    Hp[1:-1] = -400*x[:-2]*p[:-2]+(202+1200*x[1:-1]**2-400*x[2:])*p[1:-1] \
    -400*x[1:-1]*p[2:]
    Hp[-1] = -400*x[-2]*p[-2] + 200*p[-1]
    return Hp

@xl_func
@xl_arg('x', 'numpy_array', ndim=1)
def func(x, sign=1.0):
# """ Objective function """
    return sign*(2*x[0]*x[1] + 2*x[0] - x[0]**2 - 2*x[1]**2)

def func_deriv(x, sign=1.0):
# """ Derivative of objective function """
    dfdx0 = sign*(-2*x[0] + 2*x[1] + 2)
    dfdx1 = sign*(2*x[0] - 4*x[1])
    return np.array([ dfdx0, dfdx1 ])

def func2(x):
    return -2*x**4 + 2*x**3 + -16*x**2 + -60*x + 100

def func3(x, a, b):
    return -2*x**4 + 2*x**3 + -16*x**2 + -a*x + b
    
def func3a(x, args):
    a = args[0]
    b = args[1]
    return -2*x**4 + 2*x**3 + -16*x**2 + -a*x + b

def func4(x):
    return abs(-2*x**4 + 2*x**3 + -16*x**2 + -60*x + 100)
    
@xl_func(category = "Scipy", help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.savgol_filter.html!0")
@xl_arg('x', 'numpy_array',ndim=1)
@xl_arg('window_length', 'int')
@xl_arg('polyorder', 'int')
@xl_arg('deriv', 'int')
@xl_arg('mode', 'str')
@xl_return('numpy_column')
def py_sagvol(x, window_length, polyorder, deriv = 0, mode = 'interp'):
    """
Apply a Savitzky-Golay filter to an array.

:param x: The data to be filtered.
:param window_length : The length of the filter window.
:param polyorder : The order of the polynomial used to fit the samples.
    """
    return sig.savgol_filter(x, window_length, polyorder, deriv, mode = mode)

@xl_func()
@xl_arg('func', 'str')
@xl_arg('var', 'str')
@xl_arg('xrange', 'numpy_array',ndim=1)
@xl_arg('yrange', 'numpy_array',ndim=1)
@xl_arg('params', 'str[]')
@xl_arg('vals', 'float[]')
def plotfunc(func, var, xrange, yrange, params, vals):
    xw = xl_app()
    if var == '': var = 'x'
   
    xmin = xrange[0]
    xmax = xrange[1]
    xnum = int(xrange[2])
 
# Convert params from strings to variables with the value given in vals
    for param, val in zip(params, vals):
        if param != '':
            globals()[param] = val
        else:
            break
# Create array of x values            
    x = np.linspace(xmin, xmax, xnum)
# Convert func to a lambda function and evaluate it for x
    lfunc = eval('lambda ' + var + ': ' + func)
    y = lfunc(x)
# Make a new figure and plot the results
    fig = plt.figure()   
    line1=plt.plot(x, y)
    plt.setp(line1, color='r', linewidth=1.0)
    if yrange[0] == 0:
        ymin = np.amin(y)
    else:
        ymin = yrange[0]
    if yrange[1] == 0:
        ymax = np.amax(y)
    else:
        ymax = yrange[1]
    xrng = xmax-xmin
    xmin = xmin - xrng * .05
    xmax = xmax + xrng * .05
    yrng = ymax - ymin
    if yrange[0] == None: ymin = ymin - yrng * .05
    if yrange[1] == None: ymax = ymax + yrng * .05
    plt.axis([xmin,xmax, ymin, ymax])
    xl = plt.xlabel('X')
    yl = plt.ylabel('Y')
    ttl = plt.title(func)
    plt.grid(True)
    
    # sht.pictures.add(fig, name='MyFuncplot', update=True)
    plot(fig)
    return 0
  
# def plotdat(sheetnum):
# # Get data from the spreadsheet
    # xl = xl_app()
    # #wb = xl.workbook.caller()
    
    # #sheetname = wb.sheets(sheetnum).name
    # sht = xl.ActiveSheet
    # x = xl.Range('x_range').Value
    # y = xl.Range('y_range').Value
    # #numcols = y.shape[1]
    # #colors = [(1.0, 0.4, 0.4), (0.8, 0.0, 1.0), (0.6, 1,0, 0.0)]
    
# # Make a new figure and plot the results
    # try:
        # mpstyle = xl.Range('graphstyle').Value
    # except:
        # mpstyle = 'classic'
    # try:
        # if mpstyle == None:
            # style.use('classic')
        # else:
            # style.use(mpstyle)
    # except:
        # style.use('classic')
    # fig = plt.figure()   
    # line1=plt.plot(x, y)
    # #plt.set_color_cycle(colors)
    
    # l1labels = xl_app.Range('labels').Value
    # plt.setp(line1, linewidth=2.0)
    # xmin = np.amin(x)
    # ymin = np.amin(y)
    
    # xmax = np.amax(x)
    # ymax = np.amax(y)
    
    # xrng = xmax-xmin
    # xmin = xmin - xrng * .05
    # xmax = xmax + xrng * .05
    # yrng = ymax - ymin
    # ymin = ymin - yrng * .05
    # ymax = ymax + yrng * .05
    # plt.axis([xmin,xmax, ymin, ymax])
    # xl = plt.xlabel('X')
    # yl = plt.ylabel('Y')
    # ttl = plt.title('Spline Functions')
    # plt.legend(line1, labels = l1labels, loc = 0)
    # plt.grid(True)
    
    # #plot = xw.Plot(fig)
    # #plot.show('MyDatplot', sheet=sheetnum) 
    # sht.pictures.add(fig, name='MyDatplot', update=True)
    # return 

# @xl_func
# @xl_arg('x', 'numpy_column')
# @xl_arg('y', 'numpy_column')
# @xl_arg('title', 'string')
# @xl_arg('xax', 'string')
# @xl_arg('yax', 'string')
# def simple_plot(x, y, title = '', xax = '', yax = ''):
#     # Data for plotting
#     # t = np.arange(0.0, 2.0, 0.01)
#     # s = 1 + np.sin(2 * np.pi * t)

#     # Create the figure and plot the data
#     fig, ax = plt.subplots()
#     ax.plot(x, y)

#     ax.set(xlabel=xax, ylabel=yax,
#            title=title)
#     ax.grid()

#     # Display the figure in Excel
#     plot(fig)


@xl_func
@xl_arg('x', 'numpy_column')
@xl_arg('y', 'numpy_column')
@xl_arg('title', 'string')
def py_plot(x, y, title = ''):
    fig = plt.figure()   
    line1=plt.plot(x, y)
    # Display it in Excel using pyxll.plot
    plot()
    return title  



# Numpy functions

def tuple2list(x):
    x = list(x)
    for i in range(0,len(x)):
        x[i] = list(x[i])
    return x

def list2dict(x):
    """
    Return a list as a dictionary
    """
    y = dict()
    i = 0
    for val in x:
        y[i] = val
        i += 1
    return y 





@xl_func
@xl_arg('X0', 'numpy_column')
@xl_arg('values', 'numpy_column')
@xl_return('numpy_array')
def RCForceM(X0, values):
# Return Force Moment and tension steel stress for input
# Depth of Nuetral Axis (DNA), compression face strain (Epsc) and tension steel bar diameter (dst)
   # X0 = np.array(x0)
    
    DNA = X0[0]
    Epsc = X0[1]/1.0e6
    dst = X0[2]

    Dc = values[0]
    W = values[1]
    Ec = values[2]
    dsc = values[3]
    nsc = values[4]
    Covsc = values[5]
    nst = values[6]
    Covst = values[7]
    Es = values[8]

    Asc = (dsc / 2) ** 2 * np.pi * nsc
    Dsc = Covsc + dsc / 2
    Ast = 0.0
    if dst > 0: Ast = (dst / 2) ** 2 * np.pi * nst
    Dst = Dc - (Covst + dst / 2)

    Fc = Epsc * (Ec * W * DNA / 2)
    Fst = Epsc * Ast * Es * (1 - Dst / DNA)
    Fsc = Epsc * Asc * Es * (1 - Dsc / DNA)
    if Dsc < DNA : Fsc = Fsc * (Es - Ec) / Es

    ResA = np.zeros(3)
    ResA[0] = (Fc + Fst + Fsc) / 1000.
    ResA[1] = (Fc * (Dc / 2 - DNA / 3) + Fst * (Dc / 2 - Dst) + Fsc * (Dc / 2 - Dsc)) / 1000000. 
    ResA[2] = Fst/Ast

    return ResA


def RCForceMT(x0, values):
# Return the difference of Force Moment and tension steel stress from target values for input
# Depth of Nuetral Axis (DNA), compression face strain (Epsc) and tension steel bar diameter (dst)

    x0 = np.array(x0)
    Target = np.array(values[0])
    values2 = values[1]

    ResA = RCForceM(x0, values2) - Target
    return ResA

@xl_func
@xl_arg('pt1', 'numpy_row')
@xl_arg('pt2', 'numpy_row')
def py_VincentyDist(pt1, pt2):
    return gpdist.distance(pt1, pt2).m


# @xl_func
# @xl_arg('patterns', 'str[]')
# @xl_arg('n', 'int')
# def closeMatches(patterns, word, n =3, cutoff = 0.6): 
#      return get_close_matches(word, patterns, n, cutoff) 

@xl_func()
def dirpath():
    return  os.getcwd()


@xl_func(': float', volatile=True)
def start_time():
    return time.time()
 
 
@xl_func('float start_time, var x')
def end_time(start_time, x):
    return time.time() - start_time

@xl_func
@xl_arg('A', 'numpy_array<var>')
@xl_return('obj')
def py_cache(A):
    return A

# @xl_func
# @xl_arg('A', 'obj')
# @xl_return('numpy_array')
# def py_array(A):

#     try:
#         return A
#     except:
#         return np.array([str(type(A))])

@xl_func
@xl_arg('A', 'obj')
@xl_arg('rows', 'int')
@xl_arg('cols', 'int')
@xl_return('numpy_array')
def py_array_part(A, rows = 0, cols = 1):    
    try:
        if len(A.shape) == 1:
            if rows == 0:
                return A[0:]
            else:
                return A[0:rows]
        else:
            if rows == 0:
                return A[0:, 0:cols]
            else:
                return A[0:rows, 0:cols]
    except:
        return np.array([str(type(A))])

@xl_func
@xl_arg('dat', 'str')
@xl_arg('start', 'int')
@xl_arg('end', 'int')
@xl_return('numpy_array<var>')
def ExtractNums(dat, start = 0, end = 0):
    dat = dat[start:]
    dat = dat.split(',')
    n = len(dat)
    dat[n-1] = dat[n-1][0:-(end)]
    for i in range(0, len(dat)):
        try:
            dat[i] = float(dat)
        except:
            pass
    return np.array(dat, dtype=np.float64)



@xl_func
@xl_return('dict')
def TestFuncArgs(b, a, start, d = 11, c = 10, e = None, f = None):
    func = currentframe()
    kwargs = getfuncargs(func, start)
    # argspec = getargvalues(func)
    # argnames = argspec[0] 
    # argdict = argspec.locals
    # start = out
    # kwargs = {}
    # i = 0
    # for name in argnames:
    #     if i >= start:
    #         val = argdict[name]
    #         if  val is not None: kwargs[name] = val
    #     else:
    #         i = i+1
    return  kwargs

def getfuncargs(func, start, last=0):
    argspec = getargvalues(func)
    argnames = argspec[0] 
    argdict = argspec.locals
    kwargs = {}
    i = 1
    if last == 0: last = len(argnames)
    for name in argnames:
        if i >= start:
            if i <= last:
                val = argdict[name]
                if  val is not None: kwargs[name] = val
        i = i+1
    return  kwargs

##@xl_func
#@xl_arg('ca', 'numpy_array<float>',ndim=1)
#@xl_arg('maxiter', 'int')
#def mandelbrotudf(ca,maxiter):
#    c = np.complex(ca[0], ca[1])
#    z = np.complex(ca[0], ca[1])
#    for n in range(maxiter):
#        if abs(z) > 2:
#            return abs(z) #n
#        z = z*z + c
#    return abs(z) #0


# @jit
def mandelbrot(z,maxiter,horizon,log_horizon):
    c = z
    for n in range(maxiter):
        az = abs(z)
        if az > horizon:
            return n - np.log(np.log(az))/np.log(2) + log_horizon
        z = z*z + c
    return 0

# @njit(parallel = True)
def mandelbrot2(creal,cimag,maxiter):
    real = creal
    imag = cimag
    for n in prange(maxiter):
        real2 = real*real
        imag2 = imag*imag
        if real2 + imag2 > 4.0:
            return n+1
        imag = 2* real*imag + cimag
        real = real2 - imag2 + creal       
    return 0

# @jit(nopython=True)
def mandelbrot3(x, y, max_iters):
    """
    Given the real and imaginary parts of a complex number,
    determine if it is a candidate for membership in the Mandelbrot
    set given a fixed number of iterations.
    """
    i = 0
    c = complex(x,y)
    z = 0.0j
    for i in range(max_iters):
        z = z * z + c
        if (z.real * z.real + z.imag * z.imag) >= 4:
            return i+1

    return 0 #255

@xl_func
@xl_arg('width', 'int')
@xl_arg('height', 'int')
@xl_arg('maxiter', 'int')
# @jit
def py_mandelbrot_set(xmin,xmax,ymin,ymax,width,height,maxiter):
    #horizon = 2.0 ** 40
    #log_horizon = np.log(np.log(horizon))/np.log(2)
    stime = time.perf_counter()
    numbands = 16
    r1 = np.linspace(xmin, xmax, width)
    r2 = np.linspace(ymin, ymax, height)
    #n3 = 0 #np.zeros((width,height), dtype = int)
    #nrows = width*height+1
    #ncols = numbands*2
    plotxy = mandelplot(r1, r2, maxiter, width, height, numbands)
    plotxy[0,1] = time.perf_counter()-stime
    return plotxy

@xl_func
@xl_arg('width', 'int')
@xl_arg('height', 'int')
@xl_arg('maxiter', 'int')
# @jit
def py_mandelbrot_set2(xmin,xmax,ymin,ymax,width,height,maxiter):
    stime = time.time()
    numbands = 16
    r1 = np.linspace(xmin, xmax, width)
    r2 = np.linspace(ymin, ymax, height)
    nrows = width*height
    plotxy = mandelplot2(r1, r2, width, height, nrows, maxiter, numbands)
    # plotxy[0,1] = time.time()-stime
    return plotxy

# @jit
def mandelplot(r1, r2, maxiter, nrows, ncols, numbands):
    plotxy = np.zeros((nrows*ncols+1, numbands*2))
    lastrow = np.zeros(numbands, dtype = int)
    for j in range(0, ncols):
        for i in range(0, nrows):
            n3 = mandelbrot3(r1[i], r2[j], maxiter)
            if n3 > 0:
                col = int((n3-1) * (numbands / maxiter))*2 
                if col > ncols - 2: col = ncols - 2
                pltrng = int(col / 2)
                row = lastrow[pltrng] + 1 
                lastrow[pltrng] = row
                plotxy[row, col] = r1[i]
                colp1 = col+1
                plotxy[row, colp1] = r2[j]
    maxrows = 0
    for i in range(0, numbands):
        nrows = lastrow[i]
        col = i*2
        plotxy[0, col] = nrows
        if nrows > maxrows: maxrows = nrows
    maxrows = maxrows + 1
    return plotxy  # [0:maxrows, 0], plotxy[0:maxrows, 1]

# @jit
def mandelplot2(r1, r2, width, height, nrows, maxiter, numbands):
    plotxy = np.zeros((nrows+1, 3))
    row = 0
    for i in range(0, width):
        for j in range(0, height):
            n3 = mandelbrot3(r1[i], r2[j], maxiter)
            if n3 > 0:
                col = int((n3-1) * (numbands / maxiter)) 
                if col > numbands: col = numbands
                col = int(col)
                plotxy[row, 0] = r1[i]
                plotxy[row, 1] = r2[j]
                plotxy[row,2] = col
                row=row+1
    plotxy2 = np.zeros((row,3))
    plotxy2 = plotxy[0:row, :]
    return plotxy2  # [0:maxrows, 0], plotxy[0:maxrows, 1]

image_counter = 30

def save_image(fig):
    global image_counter
    filename = "mandelbrodt_%d.png" % image_counter
    image_counter += 1
    fig.savefig(filename)

# @xl_func
# @jit
# def mandelbrot_image(xmin,xmax,ymin,ymax,width=10,height=10,maxiter=256, msize=2):
#     stime = time.time()
#     dpi = 72
#     img_width = dpi * int(width)
#     img_height = dpi * int(height)
#     xyz = py_mandelbrot_set2(xmin,xmax,ymin,ymax,img_width,img_height,maxiter)
#     times = np.zeros((3,1))
#     times[0,0] = time.time() - stime
#     # return xyz
#     # rtn = np.zeros((len(x)-1, 2))
#     # rtn[:,0] = x[1:]
#     # rtn[:,1] = y[1:]
    
#     # fig, ax = plt.subplots(figsize=(width, height),dpi=72)
#     # ticks = np.arange(0,img_width,3*dpi)
#     # x_ticks = xmin + (xmax-xmin)*ticks/img_width
#     # plt.xticks(ticks, x_ticks)
#     # y_ticks = ymin + (ymax-ymin)*ticks/img_width
#     # plt.yticks(ticks, y_ticks)
    
#     fig = px.scatter(xyz, x = xyz[1:,0], y = xyz[1:,1])
#     fig.update_traces(marker = dict(size = msize, color = xyz[1:,2]))
#     times[1,0] = time.time() - stime - times[0,0]
#     plot(fig)
#     times[2,0] = time.time() - stime - times[1,0]
#     return times

@xl_func()
@xl_arg('xs', 'numpy_column<float>')
@xl_arg('ys', 'numpy_column<float>')
@xl_arg('span', 'int')
@xl_return('numpy_array')
def py_ewma(xs, ys, span):
    # calculate the moving average
    xs = pd.DataFrame(xs)
    ys = pd.DataFrame(ys)
    ewma_ys = ys.ewm(span=span)
    return ewma_ys.mean().values

 
@xl_func("numpy_column<float> xs, "
         "numpy_column<float> ys, "
         "int span: string")
def mpl_plot_ewma(xs, ys, span):
    # calculate the moving average
    # xs = pd.DataFrame(xs)
    ysd = pd.DataFrame(ys)
    ewma_ys = ysd.ewm(span=span)
    ys2 = ewma_ys.mean().values  # xs**2
    
    # plot the data
    fig, ax = plt.subplots()
    ax.plot(xs, ys, alpha=0.4, label="Raw")
    ax.plot(xs, ys2, label="EWMA")
    # plt.legend()
 
    # show the plot
    plot(fig)
 
    return "Done!"

# @xl_func
# @xl_arg('start', 'int')
# @xl_arg('stop', 'int')
# def CountLoop(start, stop):
#     n = 0
#     j = start
#     for i in range(start, stop):
#         n = n+1
#         j = j + 1
#     return [[i, j, n]]

# @xl_func
# @xl_arg('val1')
# @xl_arg('val2')
# @xl_arg('rng1', 'numpy_array', ndim=1)
# @xl_arg('rng2', 'float[]')
# @xl_arg('out', 'int')
# #@xl_return('numpy_array')
# def PassArgs(val1, val2, rng1, rng2, out):
#     if out == 1:
#         rtn = mult1(val1, val2)
#         return [rtn, val1]
#     elif out == 2:
#         rtn = mult1(rng1, val2)
#         return [rtn, rng1]
#     elif out == 3:
#         rtn = mult2(rng1, val2)
#         return [rtn, rng1]
#     elif out == 4:
#         rtn = mult3(rng1, val2)
#         return [rtn, rng1]
#     elif out == 5:
#         rtn = mult4(rng1, val2)
#         return [rtn, rng1]
#     elif out == 6:
#         rtn = mult5(rng2, val2)
#         return [rtn, rng2]
#     elif out == 7:
#         rtn = mult6(rng2, val2)
#         return [rtn, rng2]
#     elif out == 8:
#         rtn = mult7(rng2, val2)
#         return [rtn, rng2]
#     elif out == 9:
#         rtn = mult8(rng1, val2)
#         return [rtn, rng1]
#     elif out == 10:
#         rtn = mult9(rng1, val2)
#         return [rtn, rng1]
 
# def mult1(x, n):
#     y = x*n
#     x = x*n
#     return y

# def mult2(x, n):
#     y = x*n
#     x[:] = x[:]*n
#     return y

# def mult3(x, n):
#     y = x*n
#     for a in x:
#         a = a*n
#     return y

# def mult4(x, n):
#     y = x*n
#     for i in range(0, 2):
#         x[i] = x[i]*n
#     return y

# def mult5(x, n):
#     y = x
#     for i in range(0, 2):
#         x[i] = x[i]*n
#     return y

# def mult6(x, n):
#     y = x
#     for a in y:
#         a = a*n
#     return y

# def mult7(x, n):
#     y = x
#     for i in range(0, 2):
#         y[i] = y[i]*n
#     return y

# def mult8(x, n):
#     y = x
#     y[:] = y[:]*n
#     return y

# def mult9(x, n):
#     y = np.copy(x)
#     y[:] = y[:]*n
#     return y


# @xl_func
# @xl_arg('val2')
# @xl_arg('rng3', 'float[][]')
# @xl_arg('rng4', 'numpy_array', ndim=2)
# @xl_arg('out', 'int')
# #@xl_return('numpy_array')
# def PassArgs2(val2, rng3, rng4, out):
#     if out == 11:
#         rtn = mult10(rng3, val2)
#         return [rtn[0], rng3[0]]
#     elif out == 12:
#         rtn = mult11(rng3, val2)
#         return [rtn[0], rng3[0]]
#     elif out == 13:
#         rtn = mult12(rng4, val2)
#         return [rtn[0], rng4[0]]
#     elif out == 14:
#         rtn = mult13(rng4, val2)
#         return [rtn[0], rng4[0]]

# def mult10(x, n):
#     y = copy.copy(x)
#     for i in range(0, 2):
#         y[0][i] = y[0][i]*n
#     return y

# def mult11(x, n):
#     y = copy.deepcopy(x)
#     for i in range(0, 2):
#         y[0][i] = y[0][i]*n
#     return y

# def mult12(x, n):
#     y = x
#     y[0,:] = y[0,:]*n
#     return y

# def mult13(x, n):
#     y = np.copy(x)
#     y[0,:] = y[0,:]*n
#     return y

@xl_func()
@xl_arg('pnum', 'float')
def is_prime(pnum):
    pnum = int(pnum)
    if pnum == 2: return True
    if pnum <= 1 or not pnum % 2: return False
    for div in range(3,int(math.sqrt(pnum)+1),2):
        if not pnum % div: return False
    return True

@xl_func()
@xl_arg('first', 'float')
@xl_arg('last', 'float')
@xl_return('str')
def sum_prime_between(first, last):
    first = int(first)
    last = int(last)
    total = 0
    stime = time.perf_counter()
    for n in range(first, last + 1):
        if is_prime2(n):
            total += n
    secs = time.perf_counter() - stime
    return str(total) + ', ' + str(secs) + ' seconds'
    

@xl_func()
@xl_arg('num', 'int')
# @njit(fastmath=True, cache=True)
def is_prime2(num):
    if num == 2: return True
    if num <= 1 or not num % 2: return False
    for div in range(3,int(math.sqrt(num)+1),2):
        if not num % div: return False
    return True

def Call_is_prime(N):
    for i in range(N):
        is_prime(i)
    return

def Call_is_prime2(N):
    for i in range(N):
        is_prime2(i)
    return

# @njit(fastmath=True, cache=True, parallel=True)
def Call_is_prime2N(N):
    for i in prange(N):
        is_prime2(i)
    return


@xl_func()
@xl_arg('N', 'int')
def timeis_prime(N, ver = 1):
    res = [0]
    stime = time.perf_counter()
    if ver == 1:
        Call_is_prime(N)
        res[0] = time.perf_counter() - stime
    elif ver == 2:
        Call_is_prime2(N)
        res[0] = time.perf_counter() - stime
    else:
        Call_is_prime2N(N)
        res[0] = time.perf_counter() - stime
    return res


@xl_func
def py_CheckDiff(out):
    xl = xl_app()
    a = 0.1
    b = 0.2
    c = 0.3
    if out == 1:
            Checkdiff = ((a + b) + c)
    elif out == 2:
            Checkdiff = (a + (b + c))
    elif out == 3:
            Checkdiff = ((a + b) + c) - (a + (b + c))
    elif out == 4:
            TorF = ((a + b) + c) == (a + (b + c))
            Checkdiff = TorF
    elif out == 5:
            Checkdiff = 1 / 0
    elif out == 6:
            Checkdiff = 1 / -0
    elif out == 7:
            Checkdiff = 0 / 0
    elif out < 10:
            a = xl.Range("BigNum1").Value2 
            b = xl.Range("BigNum2").Value2 
            if out == 8 :
                Checkdiff = a - b
            else:
                TorF = (a == b)
                Checkdiff = TorF
    else:
        a = 10000000000000000.
        b = 9999999999999999.
        if out == 10:
            Checkdiff = a - b
        else:
            TorF = (a == b)
            Checkdiff = TorF
    return Checkdiff

@xl_func
def np_CheckDiff(out):
    xl = xl_app()
    a = np.float64(0.1)
    b = np.float64(0.2)
    c = np.float64(0.3)
    if out == 1:
            Checkdiff = ((a + b) + c)
    elif out == 2:
            Checkdiff = (a + (b + c))
    elif out == 3:
            Checkdiff = ((a + b) + c) - (a + (b + c))
    elif out == 4:
            TorF = ((a + b) + c) == (a + (b + c))
            Checkdiff = bool(TorF)
    elif out < 8:
        a = np.float64(1)
        b = np.float64(0)
        if out == 5:
            Checkdiff = a / b
        elif out == 6:
            Checkdiff = a / -b
        elif out == 7:
            Checkdiff = b / b
    elif out < 10:
            a = np.float64(xl.Range("BigNum1").Value2)
            b = np.float64(xl.Range("BigNum2").Value2)
            if out == 8 :
                Checkdiff = a - b
            else:
                TorF = (a == b)
                Checkdiff = bool(TorF)
    else:
        a = np.float64(10000000000000000)
        b = np.float64(9999999999999999)
        if out == 10:
            Checkdiff = a - b
        else:
            TorF = (a == b)
            Checkdiff = bool(TorF)
    return Checkdiff

@xl_func
@xl_return('numpy_array')
def timeinv(its = 1000000):
    its = np.int(its)
    res = np.zeros((2,3))

    np.random.seed(0) 
    vals = np.random.randint(1, 100, size = its)
   
    stime = time.perf_counter()
    inv = np.zeros(its)
    for i in range(its):
       inv[i] = 1.0/vals[i]
    
    res[0,0] = time.perf_counter()-stime
    res[1,0] = inv[i]

    np.random.seed(1) 
    vals = np.random.randint(1, 100, size = its)
    stime = time.perf_counter()
    npinv = 1.0/vals
    res[0,1] = time.perf_counter()-stime
    res[1,1] = npinv[i]
    
    np.random.seed(2)
    vals = np.random.randint(1, 100, size = its)
    
    stime = time.perf_counter()
    #jitinv = callinv2(vals, its)
    # jitinv = inv2(vals, its)
    # res[0,2] = time.perf_counter()-stime
    # res[1,2] = jitinv[i]
    return res

# @njit(fastmath=True, cache=True, parallel = False)
# def callinv2(vals, its):
#     return inv2(vals, its)

# @xl_func
# @xl_arg('its', 'int')
# @njit(fastmath=True, cache=True)
# def inv2(vals, its):
#     inv = np.zeros(its)
#     for i in range(its):
#        inv[i] = 1.0/vals[i]
#     return inv

@xl_func
def MultA(a, b):
    a = np.array(a)
    b = np.array(b)
    return a * b



def xl_getpytime1():
    return time.perf_counter()

@xl_func
def xl_timesum():
    
    timea = np.zeros((7,5))
    k = 1
    starttime = time.perf_counter()
    for i in range(0,7):
        timea[i,0] = starttime
        k = k*10
        a = sumn(k)
        timea[i,0] = time.perf_counter() - timea[i,0]
        starttime = time.perf_counter()
    timea[0,0] = a

    res = fastsumntime() 
    
    timea[:,1] = res[:,0]
    
    k = 1
    for i in range(0,7):
        timea[i,2] = time.perf_counter()
        k = k*10
        a = numpysumn(k)
        timea[i,2] = time.perf_counter() - timea[i,2]
    timea[0,2] = a
    
    k = 1
    for i in range(0,7):
        timea[i,3] = time.perf_counter()
        k = k*10
        a = fastnumpysumn(k)
        timea[i,3] = time.perf_counter() - timea[i,3]
    timea[0,3] = a
    k = 1
    for i in range(0,7):
        timea[i,4] = time.perf_counter()
        k = k*10
        a = fastnumpysumn2(k)
        timea[i,4] = time.perf_counter() - timea[i,4]
    timea[0,4] = a
    
    return timea.tolist()

def sumn(k):
    x = 0.0
    for j in range(0,k):
        x = x+j
    return x

@xl_func
# @jit(parallel = False)
def fastsumntime():
    timea2 = np.zeros((7,1))
    k = 1
    for i in range(0,7):
        timea2[i,0] = time.perf_counter()
        k = k*10
        a = fastsumn(k)
        timea2[i,0] = time.perf_counter() - timea2[i,0]
    timea2[0,0] = a    
    return timea2

# @njit(fastmath=True, cache=True)
def fastsumn(k): 
    x = 0.0   
    for j in range(0,k):
        x = x+j
    return x

@xl_func
def numpysumn(k):
    a = np.arange(k, dtype=np.int64)
    return a.sum()

@xl_func
def numpysum2(k):

    k = np.int64(k)
    a = np.arange(k)
    return a.sum()


# @njit(fastmath=True, cache=True, parallel=False)
def fastnumpysumn(k):
    b = np.arange(k)
    return np.sum(b)

# @njit(fastmath=True, cache=True, parallel=True)
def fastnumpysumn2(k):
    b = np.arange(0,k)
    b[0] = 0
    return np.sum(b)

#  nthreads = 6
size = 10**6

def func_np(a, b):
    """
 Control function using Numpy.
    """
    return np.exp(2.1 * a + 3.2 * b)

# @jit('void(double[:], double[:], double[:])', nopython=True, nogil=True)
def inner_func_nb(result, a, b):
    """
Function under test.
    """
    for i in range(len(result)):
        result[i] = math.exp(2.1 * a[i] + 3.2 * b[i])


# @njit(fastmath=True, cache=True, parallel=False)
def inner_func1(result, a, b):
    """
Function under test.
    """
    for i in range(len(result)):
        result[i] = math.exp(2.1 * a[i] + 3.2 * b[i])


# @njit(fastmath=True, cache=True, parallel=True)
def inner_func2(result, a, b):
    """
Function under test.
    """
    for i in prange(len(result)):
        result[i] = math.exp(2.1 * a[i] + 3.2 * b[i])

# @njit(fastmath=True, cache=True, parallel=True)
def inner_func3(result, a, b):
    """
Function under test.
    """
    # for i in prange(len(result)):
    # a = (2.1*a + 3.2*b)
    return np.exp(2.1*a + 3.2*b)



def timefunc(correct, s, func, n, *args, **kwargs):
    """
    Benchmark *func* and print out its runtime.
    """
    stime = time.perf_counter()
    for i in range(0, n):
        res = func(*args, **kwargs)

    return time.perf_counter() - stime, res

def make_singlethread(inner_func):
    """
    Run the given function inside a single thread.
    """
    def func(*args):
        length = len(args[0])
        result = np.empty(length, dtype=np.float64)
        inner_func(result, *args)
        return result
    return func

def make_multithread(inner_func, numthreads):
    """
    Run the given function inside *numthreads* threads, splitting its
    arguments into equal-sized chunks.
    """
    def func_mt(*args):
        length = len(args[0])
        result = np.empty(length, dtype=np.float64)
        args = (result,) + args
        chunklen = (length + numthreads - 1) // numthreads
        # Create argument tuples for each input chunk
        chunks = [[arg[i * chunklen:(i + 1) * chunklen] for arg in args]
                  for i in range(numthreads)]
        # Spawn one thread per chunk
        threads = [threading.Thread(target=inner_func, args=chunk)
                   for chunk in chunks]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return result
    return func_mt       

@xl_func
@xl_arg('n', 'int')
def time_single(n=100):
    func_nb = make_singlethread(inner_func_nb)

    a = np.random.rand(size)
    b = np.random.rand(size)

    correct = timefunc(None, "numpy (1 thread)", func_np, 1, a, b)
    timea, res = timefunc(correct, "numba (1 thread)", func_nb, n, a, b)
    return timea 

@xl_func
@xl_arg('n', 'int')
@xl_arg('nthreads', 'int')
def time_multi(n=100, nthreads = 4):
    func_nb_mt = make_multithread(inner_func_nb, nthreads)

    a = np.random.rand(size)
    b = np.random.rand(size)

    correct = timefunc(None, "numpy (1 thread)", func_np, 1, a, b)
    timea, res = timefunc(correct, "numba (%d threads)" % nthreads, func_nb_mt, n, a, b)
    return timea 


@xl_func
@xl_arg('n', 'int')
@xl_arg('nthreads', 'int')
@xl_return('numpy_array')
def time_ptrue(n=100, nthreads = None, Out = 1):
    # func_nb = make_singlethread(inner_func_nb)
    if nthreads != None: set_num_threads(nthreads)
    a = np.random.rand(size)
    b = np.random.rand(size)

    correct = timefunc(None, "numpy (1 thread)", func_np, 1, a, b)
    length = len(a)
    result = np.empty(length, dtype=np.float64)
    rtna = np.zeros((length,3))
    time1, res1 = timefunc(correct, "numba (parallel = true)", inner_func1, n, result, a, b)
    rtna[:,0] = result[:]
    result = np.empty(length, dtype=np.float64)
    time2, res2 = timefunc(correct, "numba (parallel = true)", inner_func2, n, result, a, b)
    rtna[:,1] = result[:]
    result = np.empty(length, dtype=np.float64)
    time3, res3 = timefunc(correct, "numba (parallel = true)", inner_func3, n, result, a, b)
    rtna[:,2] = res3[:]
    nth = get_num_threads()
    if Out == 1:
        return np.array([time1, time2, time3, nth])
    else:
        return rtna

#  Examples from Numba docs

@xl_func
def ident_np(n):
    x = np.arange(n)
    stime = time.perf_counter()
    y = np.cos(x) ** 2 + np.sin(x) ** 2
    t1 = time.perf_counter()-stime
    stime = time.perf_counter()
    r = np.empty_like(x)
    n = len(x)
    for i in range(n):
        r[i] = np.cos(x[i]) ** 2 + np.sin(x[i]) ** 2
    t2 = time.perf_counter()-stime
    return [[t1, y[0]], [t2, r[0]]]

@xl_func
def time_ident_npj(n):
    x = np.arange(n)
    stime = time.perf_counter()
    y = ident_npj(x)
    t1 = time.perf_counter()-stime
    stime = time.perf_counter()
    z = ident_loops(x)
    t2 = time.perf_counter()-stime
    stime = time.perf_counter()
    y2 = ident_npjp(x)
    t1_2 = time.perf_counter()-stime
    stime = time.perf_counter()
    z2 = ident_loopsp(x)
    t2_2 = time.perf_counter()-stime
    stime = time.perf_counter()
    a = do_sum(x)
    t3 = time.perf_counter()-stime
    stime = time.perf_counter()
    b = do_sum_fast(x)
    t4 = time.perf_counter()-stime
    stime = time.perf_counter()
    a2 = do_sum_p(x)
    t3_2 = time.perf_counter()-stime
    stime = time.perf_counter()
    b2 = do_sum_p_fast(x)
    t4_2 = time.perf_counter()-stime
    return [[t1, y[0]], [t2, z[0]], [t1_2, y2[0]], [t2_2, z2[0]],[t3, a], [t4, b],[t3_2, a2], [t4_2, b2]]

# @njit
def ident_npj(x):
    return np.cos(x) ** 2 + np.sin(x) ** 2

@xl_func
@xl_arg('n', 'int')
def ident_loops_nojit(n):
    x = np.arange(n)
    stime = time.perf_counter()
    r = np.zeros(n)
    for i in range(n):
        r[i] = np.cos(x[i]) ** 2 + np.sin(x[i]) ** 2
    secs = time.perf_counter() - stime
    return [secs, r[0]]

# @njit(fastmath = True)
def ident_loops(x):
    r = np.empty_like(x)
    n = len(x)
    for i in range(n):
        r[i] = np.cos(x[i]) ** 2 + np.sin(x[i]) ** 2
    return r

# @njit(parallel=True)
def ident_npjp(x):
    return np.cos(x) ** 2 + np.sin(x) ** 2

# @njit(parallel=True)
def ident_loopsp(x):
    r = np.empty_like(x)
    n = len(x)
    for i in prange(n):
        r[i] = np.cos(x[i]) ** 2 + np.sin(x[i]) ** 2
    return r


# @njit(fastmath=False)
def do_sum(A):
    acc = 0.
    # without fastmath, this loop must accumulate in strict order
    for x in A:
        acc += np.sqrt(x)
    return acc

# @njit(fastmath=True)
def do_sum_fast(A):
    acc = 0.
    # with fastmath, the reduction can be vectorized as floating point
    # reassociation is permitted.
    for x in A:
        acc += np.sqrt(x)
    return acc

# @njit(parallel=True)
def do_sum_p(A):
    # each thread can accumulate its own partial sum, and then a cross
    # thread reduction is performed to obtain the result to return
    n = len(A)
    acc = 0.
    for i in prange(n):
        acc += np.sqrt(A[i])
    return acc

# @njit(parallel=True, fastmath=True)
def do_sum_p_fast(A):
    n = len(A)
    acc = 0.
    for i in prange(n):
        acc += np.sqrt(A[i])
    return acc


@xl_func(category = "Scipy-Optimize",  help_topic="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.root.html#scipy.optimize.root!0")
@xl_arg('guess', 'float[][]')
@xl_arg('ChainLen', 'float[]')
@xl_arg('lifterXY', 'float[][]')
@xl_arg('SolveMethod', 'int')
@xl_arg('options', 'var[][]')
@xl_arg('out', 'int')
@xl_return('numpy_array')
def Solve4PointLift(guess, ChainLen, lifterXY, SolveMethod = 1, options = '', out = 1):
    """
 Solve 4 point lifting problem with Scipy root function.
:param guess = '': Initial guess of pulley coordinates, 3x2 array.
:param Chainlen = '': Chain lengths
:param lifterXY = '': Coordinates of lifter locations, 4x2 array.
:param SolveMethod = '': Integer, 1-10, see docs for list of solvers
:param options = '': Two column array with option names and values, see docs for available options
:param out = '': 1 (default) = Call py_SolveFS function to solve equations; 2 = Return LiftCoords results for Guess input
    """
    SFunc = ['LiftCoords', SolveMethod]
    x0 = np.array(guess[0] + guess[1] + guess[2])
    Values = lifterXY[0] + lifterXY[1] + lifterXY[2] + lifterXY[3]
    
    
    if out == 2:
        res = LiftCoords(x0, [ChainLen, Values])
        resA = np.zeros(6)
        for i in range(0, 3):
            resA[2*i] = res[2*i]
            resA[2*i+ 1] = res[2*i+1]
        return resA
    else:
        res = py_SolveFS(SFunc, x0, ChainLen, Values, options=options)
    
    resA = np.zeros((3,3))
    for i in range(0, 3):
        resA[i,0] = res[2*i][0]
        resA[i, 1] = res[2*i+1][0]
        resA[i, 2] = max(abs(res[2*i][1]), abs(res[2*i+1][1]))
    return resA


def LiftCoords(x0, values):

    Target = values[0]
    knownvals = values[1:]

    a, b, c, d, e, f, g, h = knownvals[0]
    o, p, q = Target
    
    i, j, k, l, m, n = x0
    

    res = np.zeros(6)

    res[0] = ((((i-a)**2)+((j-b)**2))**0.5)+((((c-i)**2)+((j-d)**2))**0.5)-o
    res[1] = ((((k-e)**2)+((l-f)**2))**0.5)+((((g-k)**2)+((l-h)**2))**0.5)-p
    res[2] = ((((m-i)**2)+((n-j)**2))**0.5)+((((k-m)**2)+((n-l)**2))**0.5)-q
    res[3] = (m-i)/(n-j)-(k-m)/(n-l)
    res[4] = (2*(np.arctan2((n-j),(m-i)))-np.arctan2((j-b),(i-a))-np.arctan2((j-d),(i-c)))
    res[5] = (2*(np.arctan2((n-l),(m-k)))-np.arctan2((l-f),(k-e))-np.arctan2((l-h),(k-g)))

    return res

@xl_func
@xl_arg('Parama', 'numpy_array<var>')    
def Stressatx(X, Parama): 
    ConcProps = Parama[1, :]
    Fc = ConcProps[4]
    D = Parama[0, 0]

    MaxStrain = Parama[0, 1]

    Strain = MaxStrain * X / D
    return EC2Stress(Fc, Strain, ConcProps)
                                        
                                        
def xStressatx(X, Parama):                                
    Stress = Stressatx(X, Parama)
    return Stress * X

def EC2Stress(Fck, Strain, ConcProps = []):
# ' Stress for input strain to EC2 parabolic curve in compression, or bilinear curve in tension
                                        
# Dim Fcm As Double, Epsc1 As Double, Epscu As Double, Alpha As Double, Epstu As Double, Epstm As Double, SBlock As Long, Fct As Double
# Dim Ecm As Double, Nu As Double, K As Double, ConcPropRows As Long, EC2PropsA As Variant
                                        
    if type(ConcProps) is list:
        EC2PropsA = EC2Props(Fck, 28)
        Fcm = EC2PropsA[0]
        Fct = EC2PropsA[11]
        Epsc1 = EC2PropsA[3] / 1000
        Epscu = EC2PropsA[4] / 1000
        Ecm = EC2PropsA[2] * 1000
        Alpha = 0.3
        Epstu = -0.002
        SBlock = 1
    else:
        ConcPropRows = ConcProps.shape[0]
        Alpha = ConcProps[0]
        Epstu = -ConcProps[1] / 1000000
        SBlock = 1
        if ConcPropRows > 7:
            Fct = ConcProps[3]
            Fcm = ConcProps[4]
            Epsc1 = ConcProps[5] / 1000000
            Epscu = ConcProps[6] / 1000000
            Ecm = ConcProps[7]
        else:
            Fct = EC2PropsA[11]
            Fcm = EC2PropsA[0]
            Epsc1 = EC2PropsA[3] / 1000
            Epscu = EC2PropsA[4] / 1000
            Ecm = EC2PropsA[2] * 1000

    
    Epstm = -Fct / Ecm
    if (Strain > Epscu) or (Strain < Epstu):
        return 0
    else:
        if Strain > 0:
            Nu = Strain / Epsc1
            K = 1.05 * Ecm * Epsc1 / Fcm
            return Fcm * (K * Nu - Nu** 2) / (1 + (K - 2) * Nu)
        elif Strain >= Epstm:
            return Strain * Ecm
        else:
            return Epstm * Ecm * Alpha * (1 - (Epstm - Strain) / (Epstm - Epstu))

@xl_func
@xl_arg('X')
@xl_arg('Parama', 'numpy_column')
def CircFM3600(X, Parama):
    # Force and moment function for circular sections to AS 3600-2018 and draft 2026
    R, Fc3, DNA, version, epsu, eps0, k, Out = Parama[0:8]
    
    if DNA < X: DNA = X
    chord = 2 * (R ** 2 - (R - DNA + X) ** 2) ** 0.5
    if Out == -1: return chord
    if version < 3:
        res = Fc3 * chord 
    else:
        epsc = epsu * X/DNA
        nu = epsc / eps0
        if nu <= 1:
            res = Fc3 *  ((k*nu-nu**2)/(1+(k-2)*nu)) * chord
        else:
            res = Fc3 * chord
    if Out == 1: 
        return res
    if Out == 2: mom = res * (R - (DNA - X))
    return mom