{
    'name': 'Gestion des examens',
    'version': '20.0.1.0.0',
    'summary': 'Planification des examens et des surveillances',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/groups.xml',
        'security/ir.access.csv',
        'views/room_views.xml',
        'views/proctor_views.xml',
        'views/academic_views.xml',
        'views/session_views.xml',
        'views/exam_views.xml',
        'views/dashboard_views.xml',
        'views/menus.xml',
    ],
    'application': True,
}