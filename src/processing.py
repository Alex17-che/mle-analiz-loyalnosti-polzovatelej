# Импортируем библиотеки
import pandas as pd
from sqlalchemy import create_engine
from matplotlib import pyplot as plt
from phik import phik_matrix
import seaborn as sns
import numpy as np
import os
from dotenv import load_dotenv

def course_calc(row):
    if row['currency_code'] == 'kzt':
        new_revenue = row['revenue'] * (row['curs'] / row['nominal'])
        return new_revenue
    if row['currency_code'] == 'rub':
        return row['revenue']

def is_two_count(row):
    if row['total_orders'] >= 2:
        return True
    else:
        return False

def total_orders_segm(row):
    if row['total_orders'] == 1:
        return 1
    if row['total_orders'] == 2:
        return 2
    if 3 <= row['total_orders'] <= 4:
        return 3
    if row['total_orders'] >= 5:
        return 4


class DataProcessor:
    def __init__(self, afisha_path, courses_path):
        self.afisha_path = afisha_path
        self.courses_path = courses_path
    def load_csv_afisha(self):
        df = pd.read_csv(self.afisha_path)
        return df
    def load_csv_courses(self):
        tenge_courses = pd.read_csv(self.courses_path)
        return tenge_courses
    def preprocess(self, df: pd.DataFrame, tenge_courses: pd.DataFrame):
        cols = ['user_id', 'order_ts', 'device_type_canonical',
        'event_type_main', 'service_name',
       'region_name', 'city_name', 'revenue_rub']
        df['tickets_count'] = pd.to_numeric(df['tickets_count'], downcast='integer')
        tenge_courses['data'] = pd.to_datetime(tenge_courses['data'])
        df['order_dt'] = pd.to_datetime(df['order_dt'])
        df['order_ts'] = pd.to_datetime(df['order_ts'])
        merged_df = pd.merge(df, tenge_courses, how='left', left_on='order_dt', right_on='data')
        merged_df['revenue_rub'] = merged_df.apply(course_calc, axis=1)
        before_drop_dup = merged_df.shape[0]
        merged_df = merged_df.drop_duplicates(subset=cols, keep='first').reset_index()
        after_drop_dup = merged_df.shape[0]
        merged_df = merged_df[(merged_df['revenue_rub'] <= merged_df['revenue_rub'].quantile(0.99)) & (merged_df['revenue_rub'] > 0)]
        after_perc = merged_df.shape[0]
        print('*******************************************')
        print(f"По итогам предобработки удалено {before_drop_dup - after_drop_dup} дубликатов и {after_drop_dup - after_perc} строк по условиям фильтрации суммы (положительные суммы до 99 процентиля). Осталось строк: {merged_df.shape[0]}")
        return merged_df 
    def create_profile(self, df: pd.DataFrame):
        df = df.sort_values(by='order_ts', ascending=True)
        df_client_profile = df.groupby('user_id')[['order_dt', 'device_type_canonical', 'region_name', 'event_type_main', 'order_id', 'revenue_rub', 'days_since_prev']].agg(max_order_dt=('order_dt', 'max'),
                                                     min_order_dt=('order_dt', 'min'),
                                                     first_device_type=('device_type_canonical', 'first'),
                                                     first_region=('region_name', 'first'),
                                                     first_event=('event_type_main', 'first'),
                                                     total_orders=('order_id', 'count'),
                                                     avg_revenue_rub=('revenue_rub', 'mean'),
                                                     avg_days_between_orders=('days_since_prev', 'mean'))
        df_client_profile = df_client_profile.reset_index()
        df_client_profile['is_two'] = df_client_profile.apply(is_two_count, axis=1)
        df_client_profile_filt = df_client_profile[df_client_profile['total_orders'] <= df_client_profile['total_orders'].quantile(0.99)]
        print('*******************************************')
        print(f"Создан профиль клиента. Итоговое количество строк: {df_client_profile.shape[0]}. Удалено строк: {df_client_profile.shape[0] - df_client_profile_filt.shape[0]} (фильтр по 99 процентилю для количества заказов).")
        return df_client_profile_filt
    def event_calc(self, df_client_profile: pd.DataFrame):
        event_stat = (df_client_profile.groupby('first_event')['user_id'].agg('count')/df_client_profile.shape[0]*100).round(2)
        top_event = event_stat.sort_values(ascending=False).head(1).index[0]
        print('*******************************************')
        print(f"Распределение первых мероприятий по сегментам (в %)")
        print(event_stat)
        print(f"Самая популярная категория первого мероприятия: {top_event}")
        #return event_stat
    def device_calc(self, df_client_profile: pd.DataFrame):
        profile_device = (df_client_profile.groupby('first_device_type')['user_id'].agg('count')/df_client_profile.shape[0]*100).round(2)
        print('*******************************************')
        print('Распределение устройств, с которых совершен 1-ый заказ по сегментам (в %)')
        print(profile_device)
    def region_calc(self, df_client_profile: pd.DataFrame):
        profile_region = (df_client_profile.groupby('first_region')['user_id'].agg('count')/df_client_profile.shape[0]*100).round(2).sort_values(ascending=False).head(10)
        print('*******************************************')
        print('Регионы, в которых совершен 1-ый заказ (доля в % от общего колитчества пользователей). Топ 10')
        print(profile_region)
    def two_and_more_event(self, df_client_profile: pd.DataFrame):
        is_two_event = df_client_profile.groupby('first_event').agg(is_two_count=('is_two', 'sum'),
                                                               total_count=('is_two', 'count'))
        is_two_event['is_two_share'] = (is_two_event['is_two_count'] / is_two_event['total_count']*100).round(2)
        print('*******************************************')        
        print('Количество пользователей, совершивших 2 и более заказа с общим количеством пользователей и их долей в % в разрезе по типу ПЕРВОГО МЕРОПРИЯТИЯ')
        print(is_two_event)
    def two_and_more_device(self, df_client_profile: pd.DataFrame):
        is_two_device = df_client_profile.groupby('first_device_type').agg(is_two_count=('is_two', 'sum'),
                                                                    total_count=('is_two', 'count'))
        is_two_device['is_two_share'] = (is_two_device['is_two_count'] / is_two_device['total_count']*100).round(2)
        print('*******************************************')        
        print('Количество пользователей, совершивших 2 и более заказа с общим количеством пользователей и их долей в % в разрезе по типу УСТРОЙСТВА ПЕРВОГО ЗАКАЗА')
        print(is_two_device)        
    def two_and_more_region(self, df_client_profile: pd.DataFrame):
        df_region_type = df_client_profile.groupby('first_region').agg(is_two_count=('is_two', 'sum'),
                                                                    total_count=('is_two', 'count'))

        df_region_type['is_two_share'] = (df_region_type['is_two_count'] / df_region_type['total_count']*100).round(2)
        print('*******************************************')        
        print('Количество пользователей, совершивших 2 и более заказа с общим количеством пользователей и их долей в % в разрезе по типу РЕГИОНА ПЕРВОГО ЗАКАЗА')
        print(df_region_type.sort_values(by='total_count', ascending=False).head(10))
    def user_behaviour(self, df_client_profile: pd.DataFrame):
        two_and_more = df_client_profile.loc[df_client_profile['is_two'] == True, 'avg_revenue_rub']
        one_order = df_client_profile.loc[df_client_profile['is_two'] == False, 'avg_revenue_rub']
        all_vals = pd.concat([two_and_more, one_order])
        lo = all_vals.min()
        hi = all_vals.max()
        bins = np.linspace(lo, hi, 51)
        plt.figure(figsize=(11,7))
        two_and_more.plot(kind='hist',  bins=bins, alpha=0.5, label='2 и более заказа',  color='tab:blue',density=True)
        one_order.plot(kind='hist', bins=bins, alpha=0.5, label='1 заказ', color='tab:orange',density=True)
        plt.legend()
        plt.xlabel('Средняя сумма в рублях')
        plt.ylabel('Плотность вероятности')
        plt.title('Распределение средней суммы в рублях по категориям: совершивших 1 заказ и 2 и более заказа')
        plt.show()
    def day_week_analysis(self, df_client_profile: pd.DataFrame):
        df_client_profile['min_day_of_week'] =  df_client_profile['min_order_dt'].dt.day_name()
        df_weekday_orders = df_client_profile.groupby('min_day_of_week').agg(two_and_more=('is_two', 'sum'),
                                                                     total_orders=('user_id', 'count'))
        df_weekday_orders['is_two_share'] = (df_weekday_orders['two_and_more'] / df_weekday_orders['total_orders'] * 100).round(2)
        print('*******************************************')        
        print('Количество пользователей, совершивших 2 и более заказа с общим количеством пользователей и их долей в % в разрезе ДНЯ НЕДЕЛИ ПЕРВОГО ЗАКАЗА')      
        print(df_weekday_orders)
    def phik_corr(self, df_client_profile: pd.DataFrame):
        interval_columns = ['total_orders', 'avg_revenue_rub', 'avg_days_between_orders']
        corr_matrix = df_client_profile[['total_orders', 'first_device_type', 'first_event', 'avg_revenue_rub', 'avg_days_between_orders', 'is_two']].phik_matrix(interval_cols=interval_columns)
        target_corr = corr_matrix['total_orders'].sort_values(ascending=False)
        print('*******************************************') 
        print('Анализ зависимостей total_orders через phik без изменений предыдущих данных')
        print(target_corr)
    def phik_corr_segment(self, df_client_profile: pd.DataFrame):
        df_client_profile['total_orders_segment'] = df_client_profile.apply(total_orders_segm, axis=1)
        interval_columns = ['total_orders_segment', 'avg_revenue_rub', 'avg_days_between_orders']
        corr_matrix = df_client_profile[['total_orders_segment', 'first_device_type', 'first_event', 'avg_revenue_rub', 'avg_days_between_orders', 'is_two']].phik_matrix(interval_cols=interval_columns)
        target_corr = corr_matrix['total_orders_segment'].sort_values(ascending=False)
        print('*******************************************') 
        print('Анализ зависимостей total_orders через phik с разбивкой total_orders на сегменты (1 заказ, 2 заказа, 3 или 4 заказа, более 4 заказов)')
        print(target_corr)
    def final_conclusions(self):
        print('*******************************************') 
        print('Подготовка данных:')
        print('Для анализа использовались заказы сервиса Яндекс Афиши. После фильтрации (только mobile/desktop, исключены фильмы) данне были агрегированы в 21 483 записи уникальных пользователей. Тенге пересчитаны в рубли по историческому курсу на дату заказа (поле revenue_rub), выбросы в выручке ограничены 99 процентилем, убраны отрицательные и нулевые суммы. Удалено 44 неявных дубликата. Из заказов рассчитаны агрегаты: total_orders, avg_revenue_rub, avg_days_between_orders, дата и день недели первого заказа, тип первого мероприятия.')
        print('-------------------------------------------') 
        print('Основные итоги:')
        print('               ')
        print('Наблюдения:')
        print('1. Доля клиентов с повторным заказом — около 60%.')
        print('2. Распределение числа заказов скошено вправо: медиана 2, есть клиенты с десятками и сотнями заказов.')
        print('3. Доля вернувшихся по дням недели первого заказа различается незначительно (около 60%).')
        print('4. Доля вернувшихся по типам первого мероприятия близка (около 60%)')
        print('5. phi_k показывает возможную зависимость числа заказов с avg_days_between_orders, avg_revenue_rub и признаком возврата. Требуется проверка гипотез.')
        print('6. Мобильные устройства - это около 80% заказов; доля возврата по устройствам различается незначительно.')
        print('7. География сконцентрирована: несколько регионов дают основную массу заказов, в малых регионах выборка мала.')
        print('8. У клиентов с одной покупкой средняя выручка за заказ ниже, чем у клиентов с 2 и более заказами.')
        print('               ')
        print('Предложения:')
        print('1. Быстрый повторный заказ может быть маркером лояльности, требуется проверка.')
        print('2. Персональная подборка после первой покупки может повысить возврат, требуется проверка.')
        print('3. Учёт дня недели в акциях, вероятно, не даст эффекта, можно проверить экспериментально.')
        print('               ')
        print('Рекомендации заказчику:')
        print('1. Фокус на клиентах с одной покупкой: можно протестировать персональную подборку по типу первого мероприятия и региону.')
        print('2. Театр и концерты - это категории с чуть более высокой долей возврата, можно рассмотреть как приоритет для удержания.')
        print('3. Большинство заказов с мобильных устройств, нужно поддерживать и развивать.')
        print('4. День недели: по наблюдаемым данным различий в возврате почти нет, учитывать в акциях, вероятно, нецелесообразно.')
        print('5. Пересчёт на большей выборке (например, за год) для устойчивых выводов по малым регионам и сегментам.')